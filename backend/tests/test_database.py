from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from alembic import command
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.models import (
    Campaign, CampaignAssignment, ChurnPrediction, Customer, CustomerFeature, Invoice, ModelRun, Organization, Payment,
    Subscription, UsageEvent, User,
)
from app.services.customer_features import build_customer_features
from scripts.seed import seed


def utc(year, month, day, hour=9):
    return datetime(year, month, day, hour, tzinfo=timezone.utc)


@pytest.fixture
def org(db):
    organization = Organization(name="Test", slug="test")
    db.add(organization)
    db.flush()
    return organization


def add_customer(db, org, code="CUST1", **values):
    customer = Customer(**{"organization_id": org.id, "code": code, "name": "Asha Rao", "email": "asha@test.example", "signup_date": date(2026, 1, 1), **values})
    db.add(customer)
    db.flush()
    return customer


def add_subscription(db, customer, **values):
    subscription = Subscription(**{"customer_id": customer.id, "plan": "Premium", "billing_cycle": "Monthly", "mrr": Decimal(999), "start_date": customer.signup_date, **values})
    db.add(subscription)
    db.flush()
    return subscription


def add_run(db, org, version="churn-1", status="completed"):
    run = ModelRun(organization_id=org.id, model_type="churn", version=version, algorithm="Test", status=status, trained_on_synthetic=True)
    db.add(run)
    db.flush()
    return run


def rejects(db, constraint, *rows):
    with pytest.raises(IntegrityError, match=constraint), db.begin_nested():
        db.add_all(rows)
        db.flush()


def test_models_match_migrations(alembic_config):
    command.check(alembic_config)


def test_migrations_can_be_undone_and_redone(alembic_config):
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")


def test_customer_rules(db, org):
    add_customer(db, org)
    base = {"organization_id": org.id, "name": "B", "email": "b@test.example", "signup_date": date(2026, 1, 1)}
    rejects(db, "uq_customers", Customer(code="CUST1", **base))
    rejects(db, "cancelled_has_date", Customer(code="CUST2", status="cancelled", **base))
    rejects(db, "cancelled_after_signup", Customer(code="CUST3", status="cancelled", cancelled_date=date(2025, 1, 1), **base))


def test_database_rejects_unknown_choices(db, org):
    """Raw SQL skips the Python checks, so this proves the rule is in PostgreSQL too."""
    add_subscription(db, add_customer(db, org))
    for constraint, statement in {
        "ck_customers_status": "UPDATE customers SET status = 'sleeping'",
        "ck_subscriptions_plan": "UPDATE subscriptions SET plan = 'Gold'",
    }.items():
        with pytest.raises(IntegrityError, match=constraint), db.begin_nested():
            db.execute(text(statement))


def test_user_email_ignores_case(db, org):
    db.add(User(organization_id=org.id, email="a@test.example", full_name="A"))
    db.flush()
    rejects(db, "uq_users_email_lower", User(organization_id=org.id, email="A@TEST.example", full_name="A"))


def test_one_open_subscription(db, org):
    customer = add_customer(db, org)
    first = add_subscription(db, customer)
    second = {"customer_id": customer.id, "plan": "Business", "billing_cycle": "Monthly", "mrr": 2490, "start_date": date(2026, 3, 1)}
    rejects(db, "uq_subscriptions_one_open", Subscription(**second))
    first.end_date = date(2026, 3, 1)
    db.flush()
    db.add(Subscription(**second))
    db.flush()


def test_risk_band_follows_probability(db, org):
    customer, run = add_customer(db, org), add_run(db, org)
    cases = {"0.1499": "low", "0.15": "medium", "0.35": "high", "0.5999": "high", "0.6": "critical"}
    for day, (probability, band) in enumerate(cases.items(), start=1):
        prediction = ChurnPrediction(customer_id=customer.id, model_run_id=run.id, snapshot_date=date(2026, 6, day), probability=Decimal(probability))
        db.add(prediction)
        db.flush()
        assert prediction.risk_band == band
    rejects(db, "probability_range", ChurnPrediction(customer_id=customer.id, model_run_id=run.id, snapshot_date=date(2026, 7, 1), probability=Decimal("1.2")))


def test_one_deployed_model(db, org):
    add_run(db, org, "churn-1", "deployed")
    rejects(db, "uq_model_runs_one_deployed", ModelRun(organization_id=org.id, model_type="churn", version="churn-2", algorithm="Test", status="deployed", trained_on_synthetic=True))


def test_campaign_rules(db, org):
    base = {"organization_id": org.id, "name": "Check-in", "segment": "at-risk", "channel": "Email", "message": "Hello", "start_date": date(2026, 1, 1), "end_date": date(2026, 2, 1)}
    rejects(db, "discount_matches_offer", Campaign(offer="Discount", discount_percent=80, **base))
    campaign = Campaign(offer="Discount", discount_percent=15, **base)
    db.add(campaign)
    db.flush()
    rejects(db, "holdout_not_contacted", CampaignAssignment(campaign_id=campaign.id, customer_id=add_customer(db, org).id, assignment_group="holdout", contacted_at=utc(2026, 1, 2)))


def test_features_ignore_later_data(db, org):
    customer = add_customer(db, org)
    subscription = add_subscription(db, customer)
    invoice = Invoice(customer_id=customer.id, subscription_id=subscription.id, amount=999, status="paid", paid_at=utc(2026, 5, 20), period_start=date(2026, 5, 17), period_end=date(2026, 6, 16), issued_date=date(2026, 5, 17))
    db.add(invoice)
    db.flush()
    snapshot = date(2026, 6, 1)
    db.add_all([
        Payment(invoice_id=invoice.id, amount=999, status="failed", attempted_at=utc(2026, 5, 17)),
        Payment(invoice_id=invoice.id, amount=999, status="succeeded", attempted_at=utc(2026, 5, 20)),
        UsageEvent(customer_id=customer.id, event_type="session", occurred_at=utc(2026, 4, 20), quantity=5),
        UsageEvent(customer_id=customer.id, event_type="session", occurred_at=utc(2026, 5, 31, 23), quantity=9),
        UsageEvent(customer_id=customer.id, event_type="support_ticket", occurred_at=utc(2026, 5, 1)),
        # On or after the snapshot, so none of this may count.
        UsageEvent(customer_id=customer.id, event_type="session", occurred_at=utc(2026, 6, 1, 0), quantity=100),
        Payment(invoice_id=invoice.id, amount=999, status="failed", attempted_at=utc(2026, 6, 2)),
    ])
    db.flush()
    assert build_customer_features(db, org.id, snapshot) == 1
    assert build_customer_features(db, org.id, snapshot) == 1, "running twice must refresh, not fail"
    row = db.scalars(select(CustomerFeature)).one()
    assert (row.sessions_30d, row.sessions_previous_30d, row.last_active_days) == (9, 5, 1)
    assert (row.payment_failures_90d, row.support_tickets_90d, row.revenue_to_date) == (1, 1, Decimal(999))
    assert (row.engagement_score, row.tenure_days) == (20, 151)


def test_seed_is_repeatable_and_consistent(db, org):
    today = date(2026, 12, 15)
    untouched = add_customer(db, org, "KEEP")
    totals = text("SELECT (SELECT count(*) FROM invoices), (SELECT sum(amount) FROM payments), (SELECT sum(quantity) FROM usage_events)")
    first = seed(db, 300, 7, today, reset=False)
    before = db.execute(totals).one()
    with pytest.raises(SystemExit):
        seed(db, 300, 7, today, reset=False)
    assert seed(db, 300, 7, today, reset=True) == first
    assert db.execute(totals).one() == before
    assert db.get(Customer, untouched.id) is not None, "a reset must leave other workspaces alone"

    assert first["features"] == first["current"]
    broken = {
        "activity after the last day": "SELECT count(*) FROM usage_events WHERE occurred_at >= '2026-12-15Z'",
        "activity after cancelling": "SELECT count(*) FROM usage_events e JOIN customers c ON c.id = e.customer_id WHERE e.occurred_at >= c.cancelled_date",
        "paid bill without a payment": "SELECT count(*) FROM invoices i WHERE status = 'paid' AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.invoice_id = i.id AND p.status = 'succeeded')",
        "past due without an open bill": "SELECT count(*) FROM customers c WHERE (status = 'past_due') <> EXISTS (SELECT 1 FROM invoices i WHERE i.customer_id = c.id AND i.status = 'open')",
        "open subscription after cancelling": "SELECT count(*) FROM customers c JOIN subscriptions s ON s.customer_id = c.id WHERE s.end_date IS DISTINCT FROM c.cancelled_date",
        "predictions without a model": "SELECT (SELECT count(*) FROM churn_predictions) + (SELECT count(*) FROM ltv_predictions) + (SELECT count(*) FROM model_runs)",
    }
    for problem, query in broken.items():
        assert db.scalar(text(query)) == 0, problem
    assert db.scalar(select(func.count()).select_from(Customer).where(Customer.is_synthetic)) == 300
