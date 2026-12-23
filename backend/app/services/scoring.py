"""Leaving risk and LTV scores.

Until a model is trained and deployed, every score comes from the transparent points formula below.
It is a rule of thumb, not a prediction, and it is replaced as soon as a deployed model has predictions.
"""

from dataclasses import dataclass

BASELINE_NAME = "Rule-based baseline"
CAP = 0.95


@dataclass(frozen=True)
class Signals:
    engagement: int
    sessions_30d: int
    sessions_previous_30d: int
    last_active_days: int
    payment_failures_90d: int
    support_tickets_90d: int
    # False when the company has never added usage data. Silence then says nothing about a customer.
    has_usage: bool = True


def band_for(probability: float) -> str:
    """The same limits as bandFor() in the frontend and risk_band in churn_predictions."""
    if probability >= 0.6:
        return "critical"
    if probability >= 0.35:
        return "high"
    if probability >= 0.15:
        return "medium"
    return "low"


def baseline_drivers(s: Signals) -> list[dict]:
    drivers = [
        {"label": "Failed payments", "detail": f"{s.payment_failures_90d} in the last 90 days", "points": 0.08 * s.payment_failures_90d},
        {"label": "Support tickets", "detail": f"{s.support_tickets_90d} in the last 90 days", "points": 0.04 * max(0, s.support_tickets_90d - 2)},
        {"label": "Base rate", "detail": "Applied to every customer", "points": 0.01},
    ]
    if s.has_usage:
        drivers += [
            {"label": "Low engagement", "detail": f"Engagement score {s.engagement} of 100", "points": 0.62 * (1 - s.engagement / 100) ** 2.6},
            {"label": "Inactivity", "detail": f"Last active {s.last_active_days} days ago", "points": 0.14 if s.last_active_days > 14 else 0.0},
        ]
    if s.sessions_previous_30d >= 8 and s.sessions_30d < 0.6 * s.sessions_previous_30d:
        drop = 1 - s.sessions_30d / s.sessions_previous_30d
        drivers.append({"label": "Falling usage", "detail": f"{s.sessions_30d} sessions in 30 days, down from {s.sessions_previous_30d}", "points": 0.18 * drop})
    drivers = [d for d in drivers if d["points"] >= 0.005]
    return sorted(drivers, key=lambda d: -d["points"])


def baseline_churn(s: Signals) -> tuple[float, list[dict]]:
    """Returns the probability and its drivers. Drivers are scaled so they add up to the probability."""
    drivers = baseline_drivers(s)
    raw = sum(d["points"] for d in drivers)
    if raw > CAP:
        drivers = [{**d, "points": d["points"] * CAP / raw} for d in drivers]
    probability = min(raw, CAP)
    return round(probability, 4), [{**d, "points": round(d["points"], 4)} for d in drivers]


def monthly_churn_from(probability: float) -> float:
    """Monthly cancellation rate used wherever revenue is projected forward, as in the frontend."""
    return probability * 0.5


def baseline_ltv(mrr: float, probability: float) -> float:
    """Expected revenue over the next 12 months."""
    keep = 1 - monthly_churn_from(probability)
    return round(sum(mrr * keep**month for month in range(1, 13)))
