"""Fills the database with invented customers and their history.

    python -m scripts.seed                    2,000 customers
    python -m scripts.seed --customers 100000
    python -m scripts.seed --reset            replace the demo customers, and keep the logins

Only the demo workspace is ever touched. No predictions are written, because no model exists yet.
"""

import argparse
import math
import random
import sys
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.models import AuditLog, Campaign, Customer, ModelRun, Organization, User
from app.models.enums import UserRole
from app.services.customer_features import build_customer_features

DEMO_SLUG = "demo-workspace"
PREMIUM_PRICE = Decimal(999)
BUSINESS_SEAT_PRICE = Decimal(249)
HISTORY_DAYS = 1090
CHUNK = 5000

FIRST = "Aarav Aditi Akash Amrita Ananya Arjun Bhavna Chetan Deepika Dev Divya Farhan Gaurav Harini Imran Isha Jatin Kabir Kavya Kiran Lakshmi Manish Meera Mohit Naina Neha Nikhil Pallavi Pooja Pranav Priya Rahul Ritika Sahil Sanjana Shreya Siddharth Tanvi Uday Vidya Vikram Yash Zoya Fatima Joseph Harpreet".split()
LAST = "Agarwal Bansal Bhatt Chatterjee Chopra Das Desai Fernandes Ghosh Gupta Iyer Jain Joshi Khan Kulkarni Malhotra Mehta Menon Mishra Nair Naidu Pillai Rao Reddy Saxena Shah Sharma Singh Srinivasan Thomas Trivedi Verma".split()
COMPANY_A = "Tarang Nivara Kesar Banyan Monsoon Indus Saffron Lotus Meridian Aravalli Coral Teak Harbour Juniper Cobalt Maple Nimbus Orchard Riverstone Sundial Tidal Willow".split()
COMPANY_B = "Labs Logistics Retail Health Foods Studio Analytics Textiles Learning Travel Finance Homes Motors Media Systems".split()
CITIES = "Bengaluru Mumbai Delhi Pune Hyderabad Chennai Kolkata Ahmedabad Jaipur Kochi Indore Chandigarh".split()


def at(day: date, rng: random.Random) -> datetime:
    return datetime.combine(day, time(rng.randrange(3, 16), rng.randrange(60)), timezone.utc)


def poisson(rng: random.Random, mean: float) -> int:
    limit, count, product = math.exp(-mean), 0, rng.random()
    while product > limit:
        count += 1
        product *= rng.random()
    return count


def copy(session: Session, table: str, columns: str, rows: Iterable[tuple]) -> None:
    """PostgreSQL COPY, which is far faster than INSERT for large batches."""
    with session.connection().connection.cursor() as cursor:
        with cursor.copy(f"COPY {table} ({columns}) FROM STDIN") as stream:
            for row in rows:
                stream.write_row(row)


def reserve_ids(session: Session, table: str, count: int) -> list[int]:
    query = text("SELECT nextval(pg_get_serial_sequence(:t, 'id')) FROM generate_series(1, :n)")
    return list(session.scalars(query, {"t": table, "n": count}))


def make_batch(session: Session, rng: random.Random, organization_id: int, first: int, count: int, today: date) -> None:
    customers, subscriptions, invoices, payments, events = [], [], [], [], []
    pending: list[tuple[int, list[tuple]]] = []
    customer_ids = reserve_ids(session, "customers", count)
    subscription_ids = reserve_ids(session, "subscriptions", count)

    for offset, (customer_id, subscription_id) in enumerate(zip(customer_ids, subscription_ids)):
        number = first + offset
        age = int(2 + (HISTORY_DAYS - 2) * rng.random() ** 1.5)
        signup = today - timedelta(days=age)
        plan = rng.choices(["Premium", "Business", "Free"], [42, 32, 26])[0]
        habit = min(0.98, max(0.04, (rng.random() + rng.random() + rng.random()) / 3 + (-0.1 if plan == "Free" else 0.04)))
        card_trouble = 0.0 if plan == "Free" else rng.betavariate(1, 14)

        # Low usage and unreliable cards both make a cancellation more likely.
        hazard = 0.005 + 0.075 * (1 - habit) ** 2 + 0.12 * card_trouble + (0.008 if plan == "Free" else 0)
        life = max(1, int(-math.log(1 - rng.random()) / hazard * 30))
        cancelled = signup + timedelta(days=life) if life < age else None
        # Never past yesterday, so a run never creates activity in the future.
        last_day = min(cancelled or today, today) - timedelta(days=1)

        seats = 4 + int(rng.random() ** 2 * 40) if plan == "Business" else 1
        mrr = {"Free": Decimal(0), "Premium": PREMIUM_PRICE, "Business": BUSINESS_SEAT_PRICE * seats}[plan]
        cycle = "Annual" if plan != "Free" and rng.random() < 0.28 else "Monthly"

        bills: list[tuple] = []
        still_owing = False
        start = signup
        length = 365 if cycle == "Annual" else 30
        amount = mrr * (12 if cycle == "Annual" else 1)
        while amount and start <= last_day:
            attempts, paid_at, day = [], None, start
            for _ in range(4):
                if day > last_day:
                    break
                when = at(day, rng)
                if rng.random() < card_trouble * 2.2:
                    attempts.append((when, "failed", rng.choice(["Insufficient funds", "Card expired", "Bank declined"])))
                    day += timedelta(days=3)
                else:
                    attempts.append((when, "succeeded", None))
                    paid_at = when
                    break
            # An unpaid bill stays open. After the customer leaves it is written off.
            status = "paid" if paid_at else "void" if cancelled else "open"
            still_owing = still_owing or status == "open"
            end = start + timedelta(days=length)
            bills.append((customer_id, subscription_id, amount, status, start, end, start, paid_at, attempts))
            start = end
        pending.append((customer_id, bills))

        status = "cancelled" if cancelled else "past_due" if still_owing else "active"
        person = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        company = f"{rng.choice(COMPANY_A)} {rng.choice(COMPANY_B)}"
        email = f"{person.lower().replace(' ', '.')}.{number}@{company.lower().replace(' ', '')}.example"
        customers.append((customer_id, organization_id, f"CUST{number:07d}", person, company, email, rng.choice(CITIES), status, signup, cancelled, True))
        subscriptions.append((subscription_id, customer_id, plan, cycle, seats, mrr, signup, cancelled))

        # Usage falls away in the eight weeks before someone cancels. That is the pattern a churn model can learn.
        day = signup + timedelta(days=rng.randrange(7))
        while day <= last_day:
            level = habit * 14
            if cancelled:
                level *= min(1.0, max(0.1, (cancelled - day).days / 56))
            sessions = poisson(rng, level)
            if sessions:
                events.append((customer_id, "session", at(day, rng), sessions))
            if rng.random() < 0.06 + 0.06 * (1 - habit):
                events.append((customer_id, "support_ticket", at(day, rng), 1))
            day += timedelta(days=7)

    flat = [bill for _, bills in pending for bill in bills]
    for invoice_id, bill in zip(reserve_ids(session, "invoices", len(flat)), flat):
        invoices.append((invoice_id, *bill[:-1]))
        payments.extend((invoice_id, bill[2], status, "card", reason, when) for when, status, reason in bill[-1])

    copy(session, "customers", "id, organization_id, code, name, company, email, city, status, signup_date, cancelled_date, is_synthetic", customers)
    copy(session, "subscriptions", "id, customer_id, plan, billing_cycle, seats, mrr, start_date, end_date", subscriptions)
    copy(session, "invoices", "id, customer_id, subscription_id, amount, status, period_start, period_end, issued_date, paid_at", invoices)
    copy(session, "payments", "invoice_id, amount, status, method, failure_reason, attempted_at", payments)
    copy(session, "usage_events", "customer_id, event_type, occurred_at, quantity", events)


def seed(session: Session, customers: int, seed_value: int, today: date, reset: bool) -> dict[str, int]:
    existing = session.scalar(select(Organization).where(Organization.slug == DEMO_SLUG))
    if existing and not reset:
        raise SystemExit("The demo workspace already has data. Add --reset to delete it and start again.")
    if existing:
        # The company and its users stay, so nobody loses their login.
        organization = existing
        for table in (Campaign, ModelRun, AuditLog, Customer):
            session.execute(delete(table).where(table.organization_id == organization.id))
    else:
        organization = Organization(name="RetainIQ Demo Workspace", slug=DEMO_SLUG, website="https://retainiq.example", industry="Software", company_size="11 to 50")
        session.add(organization)
        session.flush()
        session.add(User(organization_id=organization.id, email="sumit@retainiq.example", full_name="Sumit Bhamu", role=UserRole.ADMIN))
    session.flush()

    rng = random.Random(seed_value)
    for start in range(0, customers, CHUNK):
        make_batch(session, rng, organization.id, start + 1, min(CHUNK, customers - start), today)
        print(f"  {min(start + CHUNK, customers):,} of {customers:,} customers")
    session.execute(text("ANALYZE"))
    features = build_customer_features(session, organization.id, today)
    current = session.scalar(select(func.count()).select_from(Customer).where(Customer.organization_id == organization.id, Customer.cancelled_date.is_(None)))
    return {"customers": customers, "current": current or 0, "features": features}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--customers", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=42, help="same seed and date, same data")
    parser.add_argument("--today", type=date.fromisoformat, default=datetime.now(timezone.utc).date(), help="last day of history, YYYY-MM-DD")
    parser.add_argument("--reset", action="store_true", help="delete the demo workspace's customers and campaigns first")
    args = parser.parse_args()
    if args.customers < 1:
        parser.error("--customers must be 1 or more")
    if settings.app_env == "production":
        sys.exit("Sample data can't be loaded when APP_ENV is production.")
    try:
        with Session(engine) as session, session.begin():
            result = seed(session, args.customers, args.seed, args.today, args.reset)
    except OperationalError as error:
        sys.exit(f"Can't connect to PostgreSQL. Start Docker and check DATABASE_URL in .env.\n{error.orig}")
    except ProgrammingError as error:
        sys.exit(f"The tables are missing or out of date. Run: alembic upgrade head\n{error.orig}")
    print(f"Done: {result['customers']:,} synthetic customers, {result['current']:,} current, {result['features']:,} feature rows.")


if __name__ == "__main__":
    main()
