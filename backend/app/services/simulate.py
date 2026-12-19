"""A copy of frontend/src/lib/simulate.ts, so the dashboard and the simulator agree."""

DEFAULT_INPUTS = {
    "minimum_band": "high",
    "reach_percent": 70,
    "save_rate_percent": 35,
    "discount_percent": 15,
    "discount_months": 3,
    "cost_per_customer": 120,
    "horizon_months": 12,
}


def simulate(pool: dict, inputs: dict = DEFAULT_INPUTS) -> dict:
    """Compares doing nothing with running a retention campaign on `pool`."""
    reach = inputs["reach_percent"] / 100
    discount = inputs["discount_percent"] / 100
    keep_base = 1 - pool["monthly_churn"]
    keep_reached = 1 - pool["monthly_churn"] * (1 - inputs["save_rate_percent"] / 100)
    reached = round(pool["customers"] * reach)
    contact_cost = reached * inputs["cost_per_customer"]

    gross_saved = discount_cost = 0.0
    months = []
    for month in range(1, inputs["horizon_months"] + 1):
        baseline = pool["mrr"] * keep_base**month
        reached_revenue = pool["mrr"] * reach * keep_reached**month
        given = reached_revenue * discount if month <= inputs["discount_months"] else 0
        scenario = pool["mrr"] * (1 - reach) * keep_base**month + reached_revenue - given
        discount_cost += given
        gross_saved += scenario + given - baseline
        months.append({"label": f"M{month}", "baseline": baseline, "scenario": scenario, "cumulative_net": gross_saved - discount_cost - contact_cost})

    spend = discount_cost + contact_cost
    net_saved = gross_saved - spend
    horizon = inputs["horizon_months"]
    last_negative = max((i for i, m in enumerate(months) if m["cumulative_net"] <= 0), default=-1)
    return {
        "pool": pool,
        "reached": reached,
        "retained": round(pool["customers"] * reach * (keep_reached**horizon - keep_base**horizon)),
        "gross_saved": gross_saved,
        "discount_cost": discount_cost,
        "contact_cost": contact_cost,
        "net_saved": net_saved,
        "return_on_spend": net_saved / spend if spend > 0 else None,
        # The month after which the total stays positive, not a brief crossing.
        "break_even_month": last_negative + 2 if net_saved > 0 else None,
        "months": months,
    }
