"""Writes the sample CSV files that the Import data page offers for download.

    python -m scripts.make_sample_files

The customers are invented, with the same method as the demo workspace. They are made inside a transaction that is
undone at the end, so your database doesn't change. Every email ends in .example, which marks them as invented.
"""

import csv
import random
from datetime import date
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import Organization
from scripts.seed import make_batch

FOLDER = Path(__file__).resolve().parents[2] / "frontend" / "public" / "samples"
CUSTOMERS = 600
LAST_DAY = date(2026, 12, 20)

QUERIES = {
    "customers": """
        SELECT c.code AS customer_id, c.name, c.email, c.company, c.city, s.plan, s.mrr AS monthly_amount, s.billing_cycle, s.seats,
            c.signup_date AS joined, c.cancelled_date AS "left"
        FROM customers c JOIN subscriptions s ON s.customer_id = c.id WHERE c.organization_id = :org ORDER BY c.code""",
    "usage": """
        SELECT c.code AS customer_id, (e.occurred_at AT TIME ZONE 'UTC')::date AS date, e.quantity AS sessions
        FROM usage_events e JOIN customers c ON c.id = e.customer_id
        WHERE c.organization_id = :org AND e.event_type = 'session' ORDER BY 2, 1""",
    "payments": """
        SELECT c.code AS customer_id, (p.attempted_at AT TIME ZONE 'UTC')::date AS date, p.amount,
            CASE p.status WHEN 'failed' THEN 'Failed' ELSE 'Paid' END AS status
        FROM payments p JOIN invoices i ON i.id = p.invoice_id JOIN customers c ON c.id = i.customer_id
        WHERE c.organization_id = :org ORDER BY 2, 1, 4""",
    "tickets": """
        SELECT c.code AS customer_id, (e.occurred_at AT TIME ZONE 'UTC')::date AS date
        FROM usage_events e JOIN customers c ON c.id = e.customer_id
        WHERE c.organization_id = :org AND e.event_type = 'support_ticket' ORDER BY 2, 1""",
}


def main() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    with Session(engine) as session:
        organization = Organization(name="Sample files", slug="sample-files-temporary")
        session.add(organization)
        session.flush()
        make_batch(session, random.Random(42), organization.id, 1, CUSTOMERS, LAST_DAY)
        for name, query in QUERIES.items():
            result = session.execute(text(query), {"org": organization.id})
            rows = result.all()
            with open(FOLDER / f"sample-{name}.csv", "w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(result.keys())
                writer.writerows(rows)
            print(f"sample-{name}.csv: {len(rows):,} rows")
        session.rollback()


if __name__ == "__main__":
    main()
