"""Alerts for the bell in the header, worked out from the current data."""

from app.services.analytics import Metrics
from app.services.formatting import format_currency, format_number
from app.services.scoring import BASELINE_NAME


def notifications(metrics: Metrics, campaigns: list[dict]) -> list[dict]:
    if not metrics.all:
        return []
    items = []
    critical = sorted((c for c in metrics.current if c.risk_band == "critical"), key=lambda c: -c.churn_probability)
    if critical:
        top = critical[0]
        items.append({
            "id": f"risk-{top.id}", "title": f"{top.name} is at critical risk",
            "detail": f"Leaving risk is {round(top.churn_probability * 100)}%, with {format_currency(top.ltv)} LTV.",
            "href": f"/customers/{top.id}", "when": "Today",
        })
        if len(critical) > 1:
            items.append({
                "id": "risk-critical", "title": f"{format_number(len(critical))} customers are at critical risk",
                "detail": f"Together they pay {format_currency(sum(c.mrr for c in critical))} a month.",
                "href": "/customers?risk=critical", "when": "Today",
            })
    for campaign in campaigns:
        if campaign["status"] == "active" and campaign["results"]:
            items.append({
                "id": f"campaign-{campaign['id']}", "title": f"{campaign['name']} has results",
                "detail": "See how contacted customers compare with the holdout.", "href": f"/campaigns/{campaign['id']}", "when": "This week",
            })
            break
    if metrics.snapshot.churn_source == BASELINE_NAME:
        items.append({
            "id": "model-baseline", "title": "Scores come from a simple formula",
            "detail": "No leaving risk model is deployed yet, so risk scores use a rule-based baseline.", "href": "/models", "when": "Now",
        })
    return items
