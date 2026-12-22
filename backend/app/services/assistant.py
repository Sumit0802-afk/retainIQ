"""Keyword-matched answers read from the live data. Matches frontend/src/mocks/assistant.ts.

The API uses these when no Gemini key is set, or when Gemini can't answer. It never invents a figure:
every number comes from the same calculations as the dashboards.
"""

import re

from app.services.analytics import Metrics
from app.services.formatting import RISK_LABELS, format_currency, format_date, format_number, format_percent

HELP = "I can answer questions about leaving risk, at-risk customers, LTV, revenue, segments and campaigns. You can also type a customer's full name to see their risk."


def _risk_table(rows) -> dict:
    return {"columns": ["Customer", "Risk", "LTV"], "rows": [[c.name, format_percent(c.churn_probability, 0), format_currency(c.ltv)] for c in rows]}


def answer(question: str, metrics: Metrics, campaigns: list[dict]) -> dict:
    q = question.lower()
    has = lambda *words: any(word in q for word in words)

    # Names repeat in the sample data, so prefer a current customer, then the highest risk.
    named = [c for c in metrics.all if re.search(rf"\b{re.escape(c.name.lower())}\b", q)]
    if named:
        person = sorted(named, key=lambda c: (c.cancelled_date is not None, -c.churn_probability))[0]
        link = [{"label": "Open customer", "href": f"/customers/{person.id}"}]
        if person.cancelled_date:
            return {"text": f"{person.name} at {person.company} cancelled on {format_date(person.cancelled_date)}. They paid {format_currency(person.revenue_to_date)} in total.", "links": link}
        drivers = person.risk_drivers
        first = drivers[0]["label"].lower() if drivers else "no single factor"
        second = f", then {drivers[1]['label'].lower()}" if len(drivers) > 1 and drivers[1]["label"] != "Base rate" else ""
        others = f" {len(named) - 1} other customers have the same name." if len(named) > 1 else ""
        return {
            "text": f"{person.name} at {person.company} has a leaving risk of {format_percent(person.churn_probability, 0)} ({RISK_LABELS[person.risk_band].lower()}). "
                    f"The biggest factor is {first}{second}. Their LTV is {format_currency(person.ltv)}.{others}",
            "links": link,
        }

    if has("campaign", "offer", "win back", "win-back"):
        if has("create", "new", "start", "launch", "make", "draft"):
            return {
                "text": f"I would start with the at-risk segment: {format_number(len(metrics.at_risk))} customers paying {format_currency(sum(c.mrr for c in metrics.at_risk))} a month. "
                        "Keep 10% as a holdout so you can measure the effect. The form opens with that segment filled in.",
                "links": [{"label": "Create campaign", "href": "/campaigns?new=at-risk"}],
            }
        measured = [c for c in campaigns if c["results"] and c["holdout_percent"] > 0]
        if not measured:
            return {"text": "No campaign has measured results yet. Results appear once customers have been contacted and their outcome is recorded.",
                    "links": [{"label": "View campaigns", "href": "/campaigns"}]}
        lift = lambda c: c["results"]["treated_retention"] - c["results"]["holdout_retention"]
        ranked = sorted(measured, key=lambda c: -lift(c))
        return {
            "text": f"{ranked[0]['name']} did best against its holdout group. Retention was {lift(ranked[0]) * 100:.0f} points higher for customers you contacted.",
            "table": {"columns": ["Campaign", "Lift", "Retained"], "rows": [[c["name"], f"{lift(c) * 100:.0f} pts", format_number(c["results"]["retained"])] for c in ranked[:4]]},
            "links": [{"label": "View campaigns", "href": "/campaigns"}],
        }

    if has("why", "reason", "cause", "driver"):
        risk = metrics.churn("30d")
        drivers = risk["drivers"]
        if not drivers:
            return {"text": "No customer is at high risk right now, so there are no factors to compare."}
        names = [d["label"].lower() for d in drivers[:3]]
        listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
        return {
            "text": f"Among the {format_number(risk['at_risk_customers'])} customers at risk, {names[0]} adds the most to the score. The main factors are {listed}. "
                    "These are factors in the score, not proven causes.",
            "table": {"columns": ["Factor", "Customers", "Avg. points"], "rows": [[d["label"], format_number(d["customers"]), f"{d['average_points'] * 100:.0f}"] for d in drivers]},
            "links": [{"label": "Open leaving risk", "href": "/churn"}],
        }

    if has("ltv", "lifetime", "forecast", "value"):
        value = metrics.ltv()
        return {
            "text": f"Average LTV is {format_currency(value['average_ltv'])}: {format_currency(value['average_to_date'])} paid so far and "
                    f"{format_currency(value['average_predicted'])} expected over the next 12 months. The top 10% of paying customers hold {format_percent(value['tiers'][0]['share'], 0)} of the total.",
            "links": [{"label": "Open LTV analytics", "href": "/ltv"}],
        }

    if has("risk", "churn", "leaving", "cancel"):
        at_risk = sorted(metrics.at_risk, key=lambda c: -c.churn_probability)
        return {
            "text": f"{format_number(len(at_risk))} customers have a leaving risk of 15% or more. Together they pay {format_currency(sum(c.mrr for c in at_risk))} a month. These five are the most likely to leave.",
            "table": _risk_table(at_risk[:5]),
            "links": [{"label": "View at-risk customers", "href": "/customers?segment=at-risk"}],
        }

    if has("revenue", "mrr", "money", "save"):
        data = metrics.dashboard("30d")
        revenue = data["kpis"][2]
        return {
            "text": f"Monthly revenue is {format_currency(revenue['value'])}, a change of {format_percent(revenue['change'])} over 30 days. "
                    f"A campaign with the default assumptions would keep about {format_currency(data['revenue_impact']['result']['net_saved'])} over 12 months after costs.",
            "links": [{"label": "Open revenue simulator", "href": "/simulator"}],
        }

    if has("segment", "plan", "group", "engage"):
        return {
            "text": "Here is how current customers split by engagement.",
            "table": {"columns": ["Segment", "Customers", "Avg. risk"], "rows": [
                [s["name"], format_number(s["customers"]), format_percent(s["average_risk"], 0)] for s in metrics.segments() if s["group"] == "Engagement"
            ]},
            "links": [{"label": "Open segmentation", "href": "/segments"}],
        }

    if has("how many", "customers", "total"):
        return {"text": f"You have {format_number(len(metrics.current))} current customers.", "links": [{"label": "View customers", "href": "/customers"}]}

    return {"text": HELP}
