"""The dashboard's API: figures, filters, history, insights, layouts, and one company never seeing another's data."""

import json
from datetime import date, datetime, timedelta, timezone

import pytest
from google.genai import types
from pydantic import SecretStr
from sqlalchemy import select, text

from app.core.config import settings
from app.models import CampaignAssignment, CampaignOutcome, Customer, DashboardInsight, Organization
from app.services import ai_assistant
from app.services.dashboard import make_buckets, pick_interval
from app.services.snapshot import clear_snapshots, get_snapshot
from tests.test_ai_assistant import FakeGemini
from tests.test_api import CAMPAIGN, TODAY, client  # noqa: F401
from tests.test_imports import company, send  # noqa: F401

URL = "/api/v1/dashboard"


def get(client, path, status=200):  # noqa: F811
    response = client.get(URL + path)
    assert response.status_code == status, response.text
    return response.json()


def kpis(data):
    return {k["id"]: k for k in data["kpis"]}


def test_figures_agree_with_the_other_pages(client):  # noqa: F811
    data = get(client, "/overview?range=30d")
    cards = kpis(data)
    old = client.get("/api/v1/analytics/dashboard?range=30d").json()
    churn = client.get("/api/v1/analytics/churn?range=30d").json()
    everyone = client.get("/api/v1/customers?status=current&page_size=200").json()

    assert cards["customers"]["value"] == old["kpis"][0]["value"] == everyone["total"]
    assert cards["customers"]["change"] == pytest.approx(old["kpis"][0]["change"])
    assert cards["mrr"]["value"] == pytest.approx(old["kpis"][2]["value"])
    assert cards["arr"]["value"] == pytest.approx(12 * cards["mrr"]["value"])
    assert cards["ltv"]["value"] == pytest.approx(old["kpis"][3]["value"])
    assert cards["high-risk"]["value"] + cards["medium-risk"]["value"] + cards["low-risk"]["value"] == cards["customers"]["value"]
    assert [b["customers"] for b in data["riskBands"]] == [b["customers"] for b in churn["bands"]]
    assert cards["revenue-at-risk"]["value"] == pytest.approx(sum(b["revenueAtRisk"] for b in data["riskBands"])) == pytest.approx(data["revenue"]["atRisk"])
    assert sum(p["lostCustomers"] for p in data["timeline"]) == churn["churned"]
    assert data["timeline"][-1]["customers"] == cards["customers"]["value"]
    assert sum(p["value"] for p in cards["mrr"]["byPlan"]) == pytest.approx(cards["mrr"]["value"])
    assert sum(b["customers"] for b in data["health"]["bands"]) == cards["customers"]["value"]
    assert sum(p["weight"] for p in data["health"]["parts"]) == pytest.approx(1)


def test_revenue_comes_from_the_payments_table(client, db):  # noqa: F811
    data = get(client, "/overview?range=90d&interval=week")
    since = TODAY - timedelta(days=89)
    collected = db.scalar(text("SELECT SUM(amount) FROM payments WHERE status = 'succeeded' AND attempted_at >= :since"), {"since": datetime.combine(since, datetime.min.time(), timezone.utc)})
    # Bills that failed at least once before they were paid.
    recovered = db.scalar(text("""SELECT SUM(p.amount) FROM payments p WHERE p.status = 'succeeded' AND p.attempted_at >= :since
        AND EXISTS (SELECT 1 FROM payments f WHERE f.invoice_id = p.invoice_id AND f.status = 'failed' AND f.attempted_at < p.attempted_at)"""), {"since": datetime.combine(since, datetime.min.time(), timezone.utc)})
    rows = {r["id"]: r for r in data["revenue"]["comparison"]}
    assert rows["collected"]["value"] == pytest.approx(float(collected)) == pytest.approx(sum(p["collected"] for p in data["timeline"]))
    assert recovered > 0 and rows["recovered"]["value"] == pytest.approx(float(recovered))
    months = data["revenue"]["forecast"]["months"]
    assert len(months) == 12 and all(a["expected"] >= b["expected"] for a, b in zip(months, months[1:]))
    assert all(m["expected"] < m["nobodyLeaves"] for m in months)


@pytest.mark.parametrize("query, test", [
    ("plan=Business", lambda c: c["plan"] == "Business"),
    ("risk=high", lambda c: c["churnProbability"] >= 0.35),
    ("risk=low", lambda c: c["churnProbability"] < 0.15),
    ("segment=dormant", lambda c: c["engagement"] < 25),
    ("industry=Retail", lambda c: c["company"].endswith("Retail")),
    ("min_revenue=1000&max_revenue=5000", lambda c: 1000 <= c["mrr"] < 5000),
    ("max_revenue=1", lambda c: c["mrr"] == 0),
    ("plan=Premium&risk=low&industry=Health", lambda c: c["plan"] == "Premium" and c["churnProbability"] < 0.15 and c["company"].endswith("Health")),
])
def test_every_filter_reaches_every_part(client, query, test):  # noqa: F811
    everyone = client.get("/api/v1/customers?status=current&page_size=200").json()["rows"]
    page2 = client.get("/api/v1/customers?status=current&page_size=200&page=2").json()
    everyone += page2["rows"] if page2["page"] == 2 else []
    expected = [c for c in everyone if test(c)]
    assert expected

    data = get(client, f"/overview?range=90d&{query}")
    cards = kpis(data)
    assert cards["customers"]["value"] == len(expected) == data["timeline"][-1]["customers"]
    assert cards["mrr"]["value"] == pytest.approx(sum(c["mrr"] for c in expected))
    assert sum(b["customers"] for b in data["riskBands"]) == sum(b["customers"] for b in data["health"]["bands"]) == len(expected)
    assert data["revenue"]["predicted"] == pytest.approx(sum(c["predictedLtv"] for c in expected))
    assert get(client, f"/customers?{query}")["total"] == len(expected)
    assert {c["id"] for c in get(client, f"/customers/export?{query}")} == {c["id"] for c in expected}
    assert get(client, f"/history?{query}")["points"][-1]["customers"] == len(expected)


def test_dates_and_intervals(client):  # noqa: F811
    data = get(client, "/overview?range=custom&from=2026-10-01&to=2026-11-30&interval=month")
    assert [(p["start"], p["end"], p["partial"]) for p in data["timeline"]] == [("2026-10-01", "2026-10-31", False), ("2026-11-01", "2026-11-30", False)]
    assert data["meta"]["days"] == 61
    # The bars of the chart and the list behind them must match.
    october = data["timeline"][0]
    assert get(client, "/customers?view=joined&since=2026-10-01&until=2026-10-31")["total"] == october["newCustomers"]
    assert get(client, "/customers?view=left&since=2026-10-01&until=2026-10-31")["total"] == october["lostCustomers"]
    # Every interval counts the same people.
    totals = {i: sum(p["newCustomers"] for p in get(client, f"/overview?range=12m&interval={i}")["timeline"]) for i in ("day", "week", "month", "year")}
    assert len(set(totals.values())) == 1
    get(client, "/overview?range=custom&from=2026-11-30&to=2026-10-01", 422)
    get(client, "/overview?range=custom&from=2026-11-30", 422)
    get(client, "/overview?range=custom&from=2030-01-01&to=2030-02-01", 422)
    get(client, "/overview?interval=hour", 422)
    get(client, "/customers?view=nope", 422)


def test_buckets_cover_the_range_once():
    start, end = date(2025, 11, 14).toordinal(), date(2026, 12, 15).toordinal()
    for interval in ("day", "week", "month", "year"):
        buckets = make_buckets(start, end, interval)
        assert buckets[0].start == start and buckets[-1].end == end
        assert all(a.end == b.start for a, b in zip(buckets, buckets[1:]))
    assert pick_interval("day", 1000) == "week" and pick_interval("week", 1200) == "month"


def test_missing_history_is_never_invented(client):  # noqa: F811
    """The data starts about three years before TODAY, so a period of all time has nothing before it."""
    data = get(client, "/overview?range=all")
    cards = kpis(data)
    assert cards["retention"]["previous"] is None and cards["retention"]["change"] is None
    assert cards["customers"]["previous"] is None and cards["customers"]["change"] is None
    assert all(row["previous"] is None and row["change"] is None for row in data["revenue"]["comparison"])
    assert cards["saved"]["value"] is None and cards["saved"]["missing"]
    assert all(k["previous"] is None for k in get(client, "/history?range=all")["kpis"])


def test_history_ends_at_todays_scores_and_uses_past_facts(client, db):  # noqa: F811
    history = get(client, "/history?range=90d")
    cards = kpis(get(client, "/overview?range=90d"))
    last = history["points"][-1]
    assert history["enough"] and last["date"] == TODAY.isoformat()
    assert last["high"] == cards["high-risk"]["value"] and last["probability"] == pytest.approx(cards["predicted-churn"]["value"])
    assert last["revenueAtRisk"] == pytest.approx(cards["revenue-at-risk"]["value"])
    first = history["points"][0]
    there = db.scalar(text("SELECT COUNT(*) FROM customers WHERE signup_date < :day AND (cancelled_date IS NULL OR cancelled_date >= :day)"), {"day": first["date"]})
    assert first["customers"] == there
    risk = next(k for k in history["kpis"] if k["id"] == "high-risk")
    compared = next(p for p in history["points"] if p["high"] == risk["previous"] and f"{int(p['date'][-2:])} " in risk["comparedTo"])
    assert risk["change"] == pytest.approx(cards["high-risk"]["value"] / compared["high"] - 1)


def test_history_matches_what_the_formula_said_that_day(client, db):  # noqa: F811
    """Scores for an earlier date must equal a snapshot taken on that date."""
    from app.services.history import get_history
    from app.services.snapshot import build_snapshot

    org = db.scalar(select(Organization.id))
    history = get_history(db, get_snapshot(db, org))
    day = history.dates[-3]
    db.execute(text("DELETE FROM customer_features WHERE snapshot_date > :day"), {"day": date.fromordinal(day)})
    db.execute(text("UPDATE customers SET cancelled_date = NULL, status = 'active' WHERE cancelled_date >= :day"), {"day": date.fromordinal(day)})
    then = build_snapshot(db, org)
    assert then.today == day
    scored = {c.db_id: c.churn_probability for c in then.current if c.signup < day}
    past = history.on(day, None)
    assert scored == dict(zip(past.customers.tolist(), past.probability.tolist()))


def test_risk_list_searches_sorts_and_pages(client):  # noqa: F811
    first = get(client, "/customers?sort=revenueAtRisk&page_size=5")
    risks = [c["revenueAtRisk"] for c in first["rows"]]
    assert risks == sorted(risks, reverse=True) and len(risks) == 5
    top = first["rows"][0]
    assert top["revenueAtRisk"] == pytest.approx(top["mrr"] * top["churnProbability"])
    assert top["nextStep"] and top["mainReason"] and top["health"] is not None
    assert get(client, f"/customers?search={top['id']}")["total"] == 1
    assert get(client, "/customers?page=9999&page_size=50")["rows"]
    for sort in ("name", "churnProbability", "ltv", "mrr", "lastActiveDays", "health"):
        get(client, f"/customers?sort={sort}&direction=asc&view=left")
    get(client, "/customers?page_size=101", 422)


def test_customers_saved_needs_a_measured_holdout(client, db):  # noqa: F811
    campaign = client.post("/api/v1/campaigns", json={**CAMPAIGN, "startDate": "2026-11-01", "endDate": "2026-12-01"}).json()
    rows = db.scalars(select(CampaignAssignment).where(CampaignAssignment.campaign_id == int(campaign["id"]))).all()
    treated = [a for a in rows if a.assignment_group == "treatment"][:10]
    held = [a for a in rows if a.assignment_group == "holdout"][:2]
    when = datetime(2026, 12, 5, tzinfo=timezone.utc)
    for i, a in enumerate(treated):
        a.contacted_at = when - timedelta(days=20)
        db.add(CampaignOutcome(assignment_id=a.id, retained=i < 8, measured_at=when))
    db.flush()
    clear_snapshots()
    assert kpis(get(client, "/overview?range=30d"))["saved"]["value"] is None
    for i, a in enumerate(held):
        db.add(CampaignOutcome(assignment_id=a.id, retained=i == 0, measured_at=when))
    db.flush()
    clear_snapshots()
    # 80% stayed after contact and 50% without, so 3 of the 10 stayed because of the campaign.
    assert kpis(get(client, "/overview?range=30d"))["saved"]["value"] == 3
    assert kpis(get(client, "/overview?range=7d"))["saved"]["value"] is None


# Insights -----------------------------------------------------------------------------------------


def test_insights_without_a_key_say_so(client):  # noqa: F811
    report = get(client, "/insights")
    assert report["source"] == "rules" and not report["aiAvailable"] and "not AI" in report["note"]
    assert {"churn-change", "segments", "urgent-customers", "factors", "lost-revenue", "best-segments"} <= {i["topic"] for i in report["insights"]}
    for action in report["actions"]:
        target = action["target"]
        member = f"&member_of={target['memberOf']}" if target["memberOf"] else ""
        assert get(client, f"/customers?view={target['view']}{member}")["total"] == action["customers"], action["id"]
    assert client.post(f"{URL}/insights").json()["source"] == "rules"


def written(report, **changes):
    items = [{"topic": i["topic"], "title": f"AI: {i['title']}", "insight": i["insight"], "impact": i["impact"], "action": i["action"], "priority": "high"} for i in report["insights"]]
    items[0] |= changes
    return types.Part(text=json.dumps({"insights": items, "actions": [{"id": a["id"], "reason": "Worth doing this week."} for a in report["actions"]]}))


@pytest.fixture
def gemini(monkeypatch):
    def use(*replies):
        fake = FakeGemini(*replies)
        monkeypatch.setattr(settings, "gemini_api_key", SecretStr("test-key"))
        monkeypatch.setattr(ai_assistant, "RETRY_AFTER_SECONDS", 0)
        monkeypatch.setattr(ai_assistant, "make_client", lambda: fake)
        return fake

    return use


def test_gemini_writes_and_we_keep_our_own_figures(client, db, gemini):  # noqa: F811
    basic = get(client, "/insights")
    fake = gemini(written(basic))
    report = client.post(f"{URL}/insights").json()
    assert report["source"] == "gemini" and report["generatedAt"] and not report["outdated"]
    assert all(i["title"].startswith("AI: ") and i["writtenBy"] == "gemini" for i in report["insights"])
    assert [i["evidence"] for i in report["insights"]] == [i["evidence"] for i in basic["insights"]]
    assert all(a["reason"] == "Worth doing this week." for a in report["actions"])
    assert "@" not in fake.sent[0][0].parts[0].text
    # Reading again is free, and other filters have their own insights.
    assert get(client, "/insights")["source"] == "gemini" and len(fake.sent) == 1
    assert get(client, "/insights?plan=Free")["source"] == "rules"
    # A double click doesn't ask twice.
    assert "moment ago" in client.post(f"{URL}/insights").json()["note"] and len(fake.sent) == 1


def test_invented_figures_are_never_shown(client, gemini):  # noqa: F811
    basic = get(client, "/insights")
    bad = written(basic, insight="Churn jumped by 87.3% and cost ₹9.9Cr.")
    fake = gemini(bad)
    report = client.post(f"{URL}/insights").json()
    assert len(fake.sent) == 2 and "87.3%" in fake.sent[1][-1].parts[0].text
    first = report["insights"][0]
    assert first["writtenBy"] == "rules" and "87.3" not in json.dumps(report)
    assert report["insights"][1]["writtenBy"] == "gemini"


def test_a_failed_generation_keeps_the_last_insights(client, db, gemini):  # noqa: F811
    basic = get(client, "/insights")
    gemini(types.Part(text="not json"))
    report = client.post(f"{URL}/insights").json()
    assert report["source"] == "rules" and report["note"].startswith("No new insights.")
    gemini(written(basic))
    client.post(f"{URL}/insights")
    db.execute(text("UPDATE dashboard_insights SET created_at = now() - interval '1 hour'"))
    db.expire_all()
    gemini(ConnectionError("offline"))
    report = client.post(f"{URL}/insights").json()
    assert report["source"] == "gemini" and "couldn't be reached" in report["note"]


# People and companies -------------------------------------------------------------------------------


CUSTOMERS = """customer_id,name,company,industry,monthly_amount,joined,left
A1,Asha Rao,Acme One,Retail,1000,2026-01-10,
A2,Ravi Shah,Acme Two,Health,500,2026-02-10,
A3,Neha Iyer,Acme Three,Health,700,2026-02-10,2026-11-05
"""


def test_companies_never_see_each_other(client, company, db):  # noqa: F811
    acme, empty = company("acme"), company("empty")
    send(acme, "customers", CUSTOMERS)
    for viewer in (acme, empty):
        for path in ("/overview", "/history", "/insights", "/customers", "/customers/export", "/layout"):
            body = viewer.get(URL + path)
            assert body.status_code == 200, body.text
            assert "CUST0" not in body.text
    assert "Asha Rao" not in empty.get(f"{URL}/customers/export").text
    mine = get(acme, "/overview?range=all")
    assert mine["meta"]["industries"] == ["Health", "Retail"] and kpis(mine)["mrr"]["value"] == 1500
    assert get(acme, "/customers?industry=Health")["total"] == 1
    assert get(client, "/customers?search=Asha Rao&industry=Acme")["total"] == 0
    # No parameter chooses another company.
    org = db.scalar(select(Organization.id).where(Organization.slug == "demo-workspace"))
    assert get(acme, f"/customers?organization_id={org}&org={org}")["total"] == 2


def test_no_data_and_no_usage(company):  # noqa: F811
    empty = company("nothing")
    data = get(empty, "/overview")
    assert all(k["change"] is None for k in data["kpis"]) and data["cohorts"] == []
    assert get(empty, "/history") == {**get(empty, "/history"), "points": [], "enough": False}
    assert get(empty, "/insights")["insights"] == [] and get(empty, "/insights")["actions"] == []

    small = company("small")
    send(small, "customers", CUSTOMERS)
    data = get(small, "/overview?range=90d")
    assert kpis(data)["active"]["value"] is None and "usage file" in kpis(data)["active"]["missing"]
    assert [p["key"] for p in data["health"]["parts"]] == ["payments", "support"] and data["health"]["ignoredParts"]
    # A bare list of customers says nothing about their health.
    assert data["meta"]["hasHealth"] is False and get(small, "/customers")["rows"][0]["health"] is None
    assert not data["revenue"]["hasPayments"] and data["health"]["payments"]["successRate"] is None
    get(small, "/overview?plan=Free&risk=high")


def test_visitors_and_viewers(client, company, db):  # noqa: F811
    client.cookies.clear()
    for path in ("/overview", "/history", "/customers", "/customers/export", "/insights", "/layout"):
        get(client, path, 401)
    assert client.post(f"{URL}/insights").status_code == 401 and client.patch(f"{URL}/layout", json={"view": "admin"}).status_code == 401
    viewer = company("watchers", role="viewer")
    get(viewer, "/overview")
    assert viewer.post(f"{URL}/insights").status_code == 403
    assert viewer.patch(f"{URL}/layout", json={"view": "analyst"}).status_code == 200


def test_layouts_belong_to_one_person(company, db):  # noqa: F811
    first = company("desk")
    assert get(first, "/layout") == {"activeView": None, "layouts": {}}
    widgets = [{"id": "cohorts", "visible": True}, {"id": "kpis", "visible": False}]
    first.patch(f"{URL}/layout", json={"view": "analyst", "widgets": widgets})
    first.patch(f"{URL}/layout", json={"view": "manager", "widgets": widgets[:1]})
    first.patch(f"{URL}/layout", json={"view": "analyst"})
    assert get(first, "/layout") == {"activeView": "analyst", "layouts": {"analyst": widgets, "manager": widgets[:1]}}
    assert get(company("other"), "/layout")["layouts"] == {}
    assert first.delete(f"{URL}/layout/analyst").status_code == 204
    assert get(first, "/layout") == {"activeView": "analyst", "layouts": {"manager": widgets[:1]}}
    assert first.patch(f"{URL}/layout", json={"view": "boss"}).status_code == 422
    assert first.patch(f"{URL}/layout", json={"view": "admin", "widgets": [{"id": "<b>", "visible": True}]}).status_code == 422


def test_deleting_the_data_deletes_its_insights(company, db, gemini):  # noqa: F811
    owner = company("cleaner")
    send(owner, "customers", CUSTOMERS)
    gemini(written(get(owner, "/insights?range=all")))
    owner.post(f"{URL}/insights?range=all")
    mine = select(DashboardInsight).where(DashboardInsight.organization_id == owner.org)
    assert db.scalars(mine).all()
    assert owner.delete("/api/v1/imports").status_code == 204
    assert not db.scalars(mine).all() and not db.scalars(select(Customer).where(Customer.organization_id == owner.org)).all()


def test_our_own_wording_passes_the_fact_check(client, db):  # noqa: F811
    """Each insight must show every figure it mentions."""
    from app.services.analytics import Metrics
    from app.services.dashboard import Dashboard, Filters
    from app.services.insights import _facts, _problems, basic_insights

    metrics = Metrics(get_snapshot(db, db.scalar(select(Organization.id))))
    for filters in (Filters(), Filters(range="12m", plan="Business"), Filters(range="all"), Filters(range="7d", segment="dormant")):
        insights = basic_insights(Dashboard(metrics, filters))
        for insight, facts in zip(insights, _facts(insights, [])["topics"]):
            assert _problems({k: insight[k] for k in ("title", "insight", "impact", "action")}, [facts], [c.name for c in metrics.all]) == [], insight["topic"]
