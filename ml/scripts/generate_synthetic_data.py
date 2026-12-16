import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from faker import Faker

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--customers", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("data/synthetic"))
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    fake = Faker()
    Faker.seed(args.seed)
    args.output.mkdir(parents=True, exist_ok=True)

    n = args.customers
    signup_days_ago = rng.integers(30, 1500, size=n)
    signup_dates = pd.Timestamp("2026-01-01") - pd.to_timedelta(signup_days_ago, unit="D")
    plans = rng.choice(["Basic", "Pro", "Business"], size=n, p=[0.5, 0.35, 0.15])
    monthly_charges = np.select(
        [plans == "Basic", plans == "Pro", plans == "Business"],
        [499, 999, 2499],
    ).astype(float)
    engagement = rng.beta(2.2, 2.0, size=n)
    payment_failures = rng.poisson(0.35, size=n)
    support_tickets = rng.poisson(1.2, size=n)
    churn_probability = np.clip(
        0.06 + 0.32 * (1 - engagement) + 0.07 * payment_failures
        + 0.025 * support_tickets + (plans == "Basic") * 0.035,
        0.02, 0.85
    )
    churned = rng.binomial(1, churn_probability)

    customers = pd.DataFrame({
        "customer_id": [f"CUST{i:07d}" for i in range(1, n + 1)],
        "signup_date": signup_dates.date,
        "plan_type": plans,
        "billing_cycle": rng.choice(["Monthly", "Annual"], size=n, p=[0.72, 0.28]),
        "monthly_charges": monthly_charges,
        "engagement_score": engagement.round(4),
        "payment_failures_90d": payment_failures,
        "support_tickets_90d": support_tickets,
        "churned": churned,
    })
    customers.to_csv(args.output / "customers.csv", index=False)
    print(f"Created {len(customers):,} synthetic customer rows at {args.output}")

if __name__ == "__main__":
    main()
