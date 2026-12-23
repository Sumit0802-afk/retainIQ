"""Customer health: one score from 0 to 100 that says how well things are going right now.

It is a transparent points score, separate from leaving risk. Leaving risk is a prediction and may come from a trained
model. Health only describes what a customer is doing, so anyone can see what would raise it.

Works on whole columns at once, because the history scores tens of thousands of rows.
"""

import numpy as np

HEALTHY = 70
UNHEALTHY = 40

# (key, label, weight, how it is worked out, whether it needs usage data)
PARTS = [
    ("usage", "Product usage", 40, "Sessions in the last 30 days. 45 or more earns full marks.", True),
    ("payments", "Payments", 25, "Each failed payment in the last 90 days takes away 35 of 100.", False),
    ("trend", "Usage trend", 15, "This month's sessions compared with the month before. Only a drop costs marks.", True),
    ("recency", "Last activity", 10, "Full marks if active in the last 7 days, falling to 0 after 37 days.", True),
    ("support", "Support load", 10, "Up to 2 tickets in 90 days is normal. Each one more takes away 25 of 100.", False),
]


def used_parts(has_usage: bool) -> list[tuple]:
    """Without usage data, silence says nothing, so only payments and support count."""
    return [part for part in PARTS if has_usage or not part[4]]


def part_scores(engagement, sessions, previous, last_active, failures, tickets) -> dict[str, np.ndarray]:
    sessions, previous = np.asarray(sessions, float), np.asarray(previous, float)
    change = np.divide(sessions, previous, out=np.ones_like(sessions), where=previous >= 8)
    return {
        "usage": np.clip(np.asarray(engagement, float), 0, 100),
        "payments": np.clip(100 - 35 * np.asarray(failures, float), 0, 100),
        "trend": np.clip(change, 0, 1) * 100,
        "recency": np.clip((37 - np.asarray(last_active, float)) / 30, 0, 1) * 100,
        "support": np.clip(100 - 25 * np.clip(np.asarray(tickets, float) - 2, 0, None), 0, 100),
    }


def total_score(parts: dict[str, np.ndarray], has_usage: bool) -> np.ndarray:
    used = used_parts(has_usage)
    weight = sum(part[2] for part in used)
    return np.floor(sum(parts[key] * points for key, _, points, _, _ in used) / weight + 0.5)


def health_band(score: float) -> str:
    return "healthy" if score >= HEALTHY else "attention" if score >= UNHEALTHY else "unhealthy"
