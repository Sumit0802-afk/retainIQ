"""Report data for the Reports page. Matches frontend/src/services/reports.ts."""

from app.services.analytics import Metrics
from app.services.formatting import RANGE_LABELS, RISK_LABELS, format_currency, format_number, format_percent, day_label_long

REPORT_IDS = ("analytics", "churn", "ltv", "revenue")


def _columns(*specs: tuple[str, str, bool]) -> list[dict]:
    return [{"key": key, "label": label, "numeric": numeric} for key, label, numeric in specs]


def build_report(metrics: Metrics, report_id: str, range_: str) -> dict:
    as_of = day_label_long(metrics.snapshot.as_of)
    period = f"{RANGE_LABELS[range_]}, to {as_of}"
    timeline = metrics.timeline(range_)

    if report_id == "analytics":
        customers, churn, revenue, ltv = metrics.dashboard(range_)["kpis"]
        return {
            "id": report_id, "name": "Analytics overview", "description": "Customers, revenue and risk for every segment.", "period": period,
            "summary": [
                {"label": "Customers", "value": format_number(customers["value"])},
                {"label": "Monthly revenue", "value": format_currency(revenue["value"])},
                {"label": "Monthly leaving rate", "value": format_percent(churn["value"])},
                {"label": "Average LTV", "value": format_currency(ltv["value"])},
            ],
            "chart_title": "Customers over time", "chart_format": "number",
            "chart": [{"label": p["label"], "value": p["customers"]} for p in timeline],
            "columns": _columns(("segment", "Segment", False), ("customers", "Customers", True), ("mrr", "Monthly revenue (INR)", True),
                                ("ltv", "Average LTV (INR)", True), ("engagement", "Engagement", True), ("risk", "Average risk (%)", True)),
            "rows": [
                {"segment": s["name"], "customers": s["customers"], "mrr": s["mrr"], "ltv": round(s["average_ltv"]),
                 "engagement": round(s["average_engagement"]), "risk": round(s["average_risk"] * 100, 1)}
                for s in metrics.segments()
            ],
        }

    if report_id == "churn":
        churn = metrics.churn(range_)
        return {
            "id": report_id, "name": "Leaving risk report", "description": "Cancellations in the period and who is at risk now.", "period": period,
            "summary": [
                {"label": "Monthly leaving rate", "value": format_percent(churn["churn_rate"])},
                {"label": "Cancelled", "value": format_number(churn["churned"])},
                {"label": "Monthly revenue lost", "value": format_currency(churn["mrr_lost"])},
                {"label": "At risk now", "value": format_number(churn["at_risk_customers"])},
            ],
            "chart_title": "Cancellations per interval", "chart_format": "number",
            "chart": [{"label": p["label"], "value": p["churned"]} for p in timeline],
            "columns": _columns(("id", "Customer ID", False), ("name", "Customer", False), ("plan", "Plan", False), ("risk", "Leaving risk (%)", True),
                                ("band", "Risk level", False), ("mrr", "Monthly revenue (INR)", True), ("factor", "Main factor", False)),
            "rows": [
                {"id": c.id, "name": c.name, "plan": c.plan, "risk": round(c.churn_probability * 100), "band": RISK_LABELS[c.risk_band],
                 "mrr": c.mrr, "factor": c.risk_drivers[0]["label"] if c.risk_drivers else ""}
                for c in churn["high_risk"]
            ],
        }

    if report_id == "ltv":
        ltv = metrics.ltv()
        return {
            "id": report_id, "name": "LTV report", "description": "Revenue to date and expected revenue for your top 50 customers.", "period": f"As of {as_of}",
            "summary": [
                {"label": "Average LTV", "value": format_currency(ltv["average_ltv"])},
                {"label": "Paid to date", "value": format_currency(ltv["average_to_date"])},
                {"label": "Next 12 months", "value": format_currency(ltv["average_predicted"])},
                {"label": "Total expected", "value": format_currency(ltv["total_predicted"])},
            ],
            "chart_title": "Paying customers by LTV", "chart_format": "number",
            "chart": [{"label": b["label"], "value": b["count"]} for b in ltv["distribution"]],
            "columns": _columns(("id", "Customer ID", False), ("name", "Customer", False), ("plan", "Plan", False),
                                ("toDate", "Revenue to date (INR)", True), ("predicted", "Next 12 months (INR)", True), ("ltv", "LTV (INR)", True)),
            "rows": [{"id": c.id, "name": c.name, "plan": c.plan, "toDate": c.revenue_to_date, "predicted": c.predicted_ltv, "ltv": c.ltv} for c in ltv["top"]],
        }

    last = timeline[-1]
    return {
        "id": report_id, "name": "Revenue report", "description": "Monthly recurring revenue and customer movement.", "period": period,
        "summary": [
            {"label": "Monthly revenue", "value": format_currency(last["mrr"])},
            {"label": "Annualised", "value": format_currency(last["mrr"] * 12)},
            {"label": "New customers", "value": format_number(sum(p["new_customers"] for p in timeline))},
            {"label": "Cancelled", "value": format_number(sum(p["churned"] for p in timeline))},
        ],
        "chart_title": "Monthly recurring revenue", "chart_format": "currency",
        "chart": [{"label": p["label"], "value": p["mrr"]} for p in timeline],
        "columns": _columns(("period", "Period", False), ("mrr", "Monthly revenue (INR)", True), ("customers", "Customers", True),
                            ("added", "New", True), ("lost", "Cancelled", True), ("churn", "Monthly leaving rate (%)", True)),
        "rows": [
            {"period": p["period"], "mrr": p["mrr"], "customers": p["customers"], "added": p["new_customers"], "lost": p["churned"],
             "churn": round(p["churn_rate"] * 100, 1)}
            for p in reversed(timeline)
        ],
    }
