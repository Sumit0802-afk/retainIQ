"""API tests. They load a small synthetic workspace into the test database and undo it afterwards."""

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.deps import SESSION_COOKIE, get_db
from app.main import app
from app.models import AuditLog, CampaignAssignment, CampaignOutcome, ChurnPrediction, Customer, ModelRun, Organization, User
from app.services.auth import start_session
from app.services.formatting import format_currency, format_number
from app.services.scoring import Signals, band_for, baseline_churn
from app.services.snapshot import clear_snapshots
from scripts.seed import seed

TODAY = date(2026, 12, 15)
CAMPAIGN = {
    "name": "Winter check-in", "segment": "at-risk", "channel": "Email", "offer": "Discount", "discountPercent": 15,
    "message": "We miss you. Here is 15% off for the next three months.", "status": "scheduled",
    "startDate": "2026-12-20", "endDate": "2027-01-19", "holdoutPercent": 10,
}


@pytest.fixture
def client(db):
    seed(db, 400, 7, TODAY, reset=False)
    db.flush()
    clear_snapshots()
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app, cookies={SESSION_COOKIE: start_session(db, db.scalar(select(User)))})
    app.dependency_overrides.clear()
    clear_snapshots()


def get(client, path, status=200):
    response = client.get(f"/api/v1{path}")
    assert response.status_code == status, response.text
    return response.json()


def test_every_page_loads(client):
    for path in ["/meta", "/customers", "/segments", "/simulator/pools", "/analytics/ltv", "/campaigns", "/models", "/notifications"]:
        get(client, path)
    for range_ in ["7d", "30d", "90d", "12m"]:
        get(client, f"/analytics/dashboard?range={range_}")
        get(client, f"/analytics/churn?range={range_}")
        for report in ["analytics", "churn", "ltv", "revenue"]:
            get(client, f"/reports/{report}?range={range_}")
    get(client, "/analytics/churn?range=1y", 422)
    get(client, "/reports/unknown", 422)


def test_customer_keys_match_the_frontend(client):
    customer = get(client, "/customers?page_size=1")["rows"][0]
    assert set(customer) == {
        "id", "name", "company", "email", "city", "plan", "billingCycle", "seats", "mrr", "signupDate", "cancelledDate", "status",
        "engagement", "lastActiveDays", "paymentFailures90d", "supportTickets90d", "churnProbability", "riskBand", "riskDrivers",
        "revenueToDate", "predictedLtv", "ltv", "weeklyUsage",
    }
    assert len(customer["weeklyUsage"]) == 12
    assert customer["ltv"] == customer["revenueToDate"] + customer["predictedLtv"]
    assert get(client, f"/customers/{customer['id']}")["id"] == customer["id"]
    get(client, "/customers/CUST9999999", 404)


def test_figures_agree_across_pages(client):
    meta = get(client, "/meta")
    assert meta["asOf"] == TODAY.isoformat() and meta["churnScores"] == "Rule-based baseline"
    current = meta["currentCustomers"]
    dashboard = get(client, "/analytics/dashboard?range=30d")
    churn = get(client, "/analytics/churn?range=30d")
    segments = {s["id"]: s for s in get(client, "/segments")}

    assert dashboard["kpis"][0]["value"] == current
    assert sum(p["customers"] for p in dashboard["plans"]) == current
    assert sum(b["customers"] for b in churn["bands"]) == current
    assert sum(b["count"] for b in churn["distribution"]) == current
    assert sum(segments[s]["customers"] for s in ["premium", "business", "free"]) == current
    assert sum(segments[s]["customers"] for s in ["power-users", "steady", "drifting", "dormant"]) == current
    assert churn["atRiskCustomers"] == segments["at-risk"]["customers"] == dashboard["revenueImpact"]["atRiskCustomers"]
    assert get(client, "/simulator/pools")["high"]["customers"] == dashboard["revenueImpact"]["result"]["pool"]["customers"]


def test_customer_search_filters_sorts_and_pages(client):
    everyone = get(client, "/customers?page_size=200&page=1")
    assert everyone["total"] == 400 and len(everyone["rows"]) == 200
    risks = [c["churnProbability"] if not c["cancelledDate"] else -1 for c in everyone["rows"]]
    assert risks == sorted(risks, reverse=True)

    premium = get(client, "/customers?plan=Premium&status=active&page_size=200")
    assert premium["rows"] and all(c["plan"] == "Premium" and c["status"] == "active" for c in premium["rows"])

    by_name = get(client, "/customers?sort=name&direction=asc&page_size=50")["rows"]
    assert [c["name"] for c in by_name] == sorted(c["name"] for c in by_name)

    target = everyone["rows"][3]
    found = get(client, f"/customers?search={target['id'].lower()}")
    assert [c["id"] for c in found["rows"]] == [target["id"]]

    at_risk = get(client, "/customers?segment=at-risk&page_size=200")
    assert all(c["churnProbability"] >= 0.15 and c["cancelledDate"] is None for c in at_risk["rows"])
    get(client, "/customers?page_size=500", 422)
    # "current" is active and past due, like the counts on the Segmentation page.
    segments = {s["id"]: s for s in get(client, "/segments")}
    assert get(client, "/customers?plan=Premium&status=current")["total"] == segments["premium"]["customers"]
    # A page past the end shows the last page, not an empty list.
    last = get(client, "/customers?page=9999&page_size=10")
    assert last["rows"] and last["page"] == -(-last["total"] // 10)


def test_campaign_lifecycle(client, db):
    response = client.post("/api/v1/campaigns", json=CAMPAIGN)
    assert response.status_code == 201, response.text
    campaign = response.json()
    at_risk = get(client, "/analytics/churn")["atRiskCustomers"]
    assert campaign["audience"] == at_risk and campaign["owner"] == "Sumit Bhamu" and campaign["results"] is None
    holdout = db.scalar(select(CampaignAssignment).where(CampaignAssignment.assignment_group == "holdout"))
    assert holdout is not None or at_risk < 10

    assert [c["id"] for c in get(client, "/campaigns")] == [campaign["id"]]
    assert client.patch(f"/api/v1/campaigns/{campaign['id']}", json={"status": "paused"}).status_code == 204
    assert get(client, f"/campaigns/{campaign['id']}")["status"] == "paused"
    assert client.patch(f"/api/v1/campaigns/{campaign['id']}", json={"status": "sent"}).status_code == 422
    assert client.delete(f"/api/v1/campaigns/{campaign['id']}").status_code == 204
    get(client, f"/campaigns/{campaign['id']}", 404)
    get(client, "/campaigns/not-a-number", 404)
    get(client, f"/campaigns/{'9' * 30}", 404)
    actions = db.scalars(select(AuditLog.action).order_by(AuditLog.id)).all()
    assert actions == ["campaign.created", "campaign.status_changed", "campaign.deleted"]


@pytest.mark.parametrize("change", [
    {"discountPercent": 0},
    {"offer": "No offer"},
    {"endDate": "2026-12-20"},
    {"holdoutPercent": 40},
    {"message": "Too short"},
    {"segment": "everyone"},
])
def test_campaign_rules(client, change):
    assert client.post("/api/v1/campaigns", json={**CAMPAIGN, **change}).status_code == 422


def test_campaign_results_come_from_outcomes(client, db):
    campaign_id = client.post("/api/v1/campaigns", json={**CAMPAIGN, "segment": "premium", "holdoutPercent": 20}).json()["id"]
    assignments = db.scalars(select(CampaignAssignment).where(CampaignAssignment.campaign_id == int(campaign_id))).all()
    when = datetime(2026, 12, 21, 10, tzinfo=timezone.utc)
    for i, a in enumerate(assignments):
        treated = a.assignment_group == "treatment"
        if treated:
            a.contacted_at = when
        db.add(CampaignOutcome(assignment_id=a.id, opened_at=when if treated else None, accepted_at=when if treated and i % 2 else None,
                               retained=(i % 5 != 0) if treated else (i % 2 == 0), revenue_after=Decimal(11988), cost=Decimal(120) if treated else Decimal(0)))
    db.flush()
    results = get(client, f"/campaigns/{campaign_id}")["results"]
    contacted = sum(1 for a in assignments if a.assignment_group == "treatment")
    assert results["contacted"] == results["opened"] == contacted
    assert results["spend"] == 120 * contacted
    assert results["treatedRetention"] > results["holdoutRetention"]
    assert results["weekly"][-1]["contacted"] == contacted and len(results["weekly"]) == 5


def test_offers_are_recorded_not_sent(client, db):
    current = db.scalar(select(Customer).where(Customer.cancelled_date.is_(None)))
    cancelled = db.scalar(select(Customer).where(Customer.cancelled_date.is_not(None)))
    body = {"offer": "Discount", "message": "15% off for three months"}
    assert client.post("/api/v1/offers", json={**body, "customerId": current.code}).status_code == 204
    assert client.post("/api/v1/offers", json={**body, "customerId": cancelled.code}).status_code == 409
    assert client.post("/api/v1/offers", json={**body, "customerId": "CUST9999999"}).status_code == 404
    log = db.scalar(select(AuditLog).where(AuditLog.action == "offer.recorded"))
    assert log.entity_id == current.id and log.changes["sent"] is False


def test_deployed_model_replaces_the_baseline(client, db):
    org = db.scalar(select(Organization))
    customer = db.scalar(select(Customer).where(Customer.cancelled_date.is_(None)).order_by(Customer.code))
    run = ModelRun(
        organization_id=org.id, model_type="churn", version="churn-0.1.0", algorithm="XGBoost classifier", baseline_algorithm="Logistic regression",
        status="deployed", trained_on_synthetic=True, training_rows=1000, metrics={"pr_auc": 0.6, "recall": 0.7, "importance": [{"label": "Engagement", "value": 0.4}]},
        baseline_metrics={"pr_auc": 0.45, "recall": 0.75}, parameters={"features": 12}, data_split={"description": "Time-based"},
        started_at=datetime(2026, 12, 14, 9, tzinfo=timezone.utc), finished_at=datetime(2026, 12, 14, 9, 12, tzinfo=timezone.utc),
    )
    db.add(run)
    db.flush()
    db.add(ChurnPrediction(customer_id=customer.id, model_run_id=run.id, snapshot_date=TODAY, probability=Decimal("0.7123"),
                           drivers=[{"label": "Low engagement", "points": 0.5}]))
    db.flush()
    clear_snapshots()

    assert get(client, "/meta")["churnScores"] == "churn-0.1.0"
    scored = get(client, f"/customers/{customer.code}")
    assert scored["churnProbability"] == 0.7123 and scored["riskBand"] == "critical"
    assert scored["riskDrivers"] == [{"label": "Low engagement", "detail": "", "points": 0.5}]

    [model] = get(client, "/models")
    assert model["version"] == "churn-0.1.0" and model["features"] == 12 and model["runs"][0]["durationMinutes"] == 12
    assert model["status"] == "watch" and "Recall" in model["statusReason"]
    assert [m["id"] for m in model["metrics"]] == ["pr_auc", "recall"]


def test_assistant_answers_from_the_data(client):
    ask = lambda q: client.post("/api/v1/assistant/messages", json={"question": q}).json()
    at_risk = get(client, "/analytics/churn")["atRiskCustomers"]
    assert ask("Show top high-risk customers")["text"].startswith(f"{format_number(at_risk)} customers")
    assert "table" in ask("Why are customers churning?")
    assert ask("Create a retention campaign")["links"][0]["href"] == "/campaigns?new=at-risk"
    assert "No campaign has measured results" in ask("How did my campaigns do?")["text"]
    someone = get(client, "/customers?page_size=1")["rows"][0]
    assert someone["name"] in ask(f"What about {someone['name']}?")["text"]
    assert "table" not in ask("hello")
    assert client.post("/api/v1/assistant/messages", json={"question": ""}).status_code == 422


def test_baseline_score():
    quiet = Signals(engagement=5, sessions_30d=2, sessions_previous_30d=20, last_active_days=25, payment_failures_90d=6, support_tickets_90d=9)
    probability, drivers = baseline_churn(quiet)
    assert probability == 0.95
    assert sum(d["points"] for d in drivers) == pytest.approx(probability, abs=0.001)
    busy = Signals(engagement=95, sessions_30d=50, sessions_previous_30d=48, last_active_days=1, payment_failures_90d=0, support_tickets_90d=0)
    probability, drivers = baseline_churn(busy)
    assert band_for(probability) == "low" and [d["label"] for d in drivers] == ["Base rate"]
    assert [band_for(p) for p in (0.149, 0.15, 0.35, 0.6)] == ["low", "medium", "high", "critical"]


def test_formats_match_the_frontend():
    assert format_number(12345678) == "1,23,45,678"
    assert format_number(999) == "999"
    assert format_currency(4250) == "₹4,250"
    assert format_currency(320000) == "₹3.2L"
    assert format_currency(14500000) == "₹1.45Cr"
    assert format_currency(-2000) == "-₹2,000"


def test_stopped_database_gives_a_clear_message():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session as OrmSession

    engine = create_engine("postgresql+psycopg://nobody:x@127.0.0.1:1/none", connect_args={"connect_timeout": 1})

    def unreachable():
        with OrmSession(engine) as session:
            yield session

    app.dependency_overrides[get_db] = unreachable
    try:
        response = TestClient(app, cookies={SESSION_COOKIE: "any"}).get("/api/v1/campaigns")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 503 and "Docker" in response.json()["detail"]
