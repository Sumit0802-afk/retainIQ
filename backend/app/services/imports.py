"""Saves a company's CSV files into its own workspace.

Uploading a file twice changes nothing the second time:
    customers   matched by customer ID. New ones are added and known ones updated. Nobody is deleted.
    the rest    replaces what is saved for the customers in the file, between the file's first and last date.
"""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import bindparam, delete, func, select, text, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.bulk import copy, reserve_ids
from app.models import Campaign, ChurnPrediction, Customer, CustomerFeature, DashboardInsight, Invoice, LtvPrediction, ModelRun, Organization, Payment, Subscription, UsageEvent, User
from app.services.audit import record as log
from app.services.csv_files import FIELDS, PLANS, FileError, Known, Table, check_rows, date_values, parse_date, read_table, reads_month_first, suggest_mapping, suggest_plan
from app.services.customer_features import build_customer_features
from app.services.snapshot import as_of_date

KINDS = ("customers", "usage", "payments", "tickets")
# A failed payment and a later try belong to one bill when they are this close together.
RETRY_DAYS = 14
# Used for every event, because files give days. Noon keeps the day the same in nearby time zones.
NOON = time(12, tzinfo=timezone.utc)
_ROOT = Path(__file__).resolve().parents[3]
# Where models were kept before they moved into the database.
MODELS = _ROOT / "ml" / "artifacts"


def today() -> date:
    """The latest day a file may mention. India is ahead of UTC, so the computer's own date counts too."""
    return max(date.today(), datetime.now(timezone.utc).date())


def is_demo(organization: Organization) -> bool:
    return organization.slug == settings.organization_slug


def _lock(session: Session, organization_id: int) -> None:
    """Makes imports and training of one company wait for each other."""
    session.execute(select(Organization.id).where(Organization.id == organization_id).with_for_update(key_share=True))


def known_customers(session: Session, organization_id: int) -> Known:
    known = Known(today=today())
    repeated = set()
    for id_, code, email, left in session.execute(
        select(Customer.id, Customer.code, Customer.email, Customer.cancelled_date).where(Customer.organization_id == organization_id)
    ):
        known.customer_ids[code] = id_
        if left:
            known.left[code] = left
        if email:
            repeated |= {email.lower()} & known.emails.keys()
            known.emails[email.lower()] = id_
    # An email shared by several customers doesn't say which one is meant.
    for email in repeated:
        del known.emails[email]
    return known


# Checking a file -------------------------------------------------------------------------------


def clean_mapping(kind: str, table: Table, mapping: dict[str, str | None] | None) -> dict[str, str | None]:
    if mapping is None:
        return suggest_mapping(kind, table.columns)
    return {f.key: mapping.get(f.key) if mapping.get(f.key) in table.columns else None for f in FIELDS[kind]}


def _check(session: Session, organization_id: int, kind: str, data: bytes, mapping: dict | None, plans: dict[str, str], date_order: str):
    table = read_table(data)
    known = known_customers(session, organization_id)
    if kind != "customers" and not known.customer_ids:
        raise FileError("Add your customers file first. The other files are matched to those customers.")
    mapping = clean_mapping(kind, table, mapping)
    missing = [f.label for f in FIELDS[kind] if f.required and not mapping[f.key]]
    values = date_values(kind, table, mapping)
    guess = reads_month_first(values)
    month_first = date_order == "month" or (date_order == "auto" and bool(guess))
    plans = {name: plan for name, plan in plans.items() if plan in PLANS}
    checked = None if missing else check_rows(kind, table, mapping, month_first, known, plans)
    return table, known, mapping, missing, values, guess, month_first, plans, checked


def preview(session: Session, organization_id: int, kind: str, data: bytes, mapping: dict | None, plans: dict[str, str], date_order: str) -> dict:
    """What would happen if this file were saved. Changes nothing."""
    table, known, mapping, missing, values, guess, month_first, plans, checked = _check(session, organization_id, kind, data, mapping, plans, date_order)
    # A date with both numbers under 13 shows best how the order is read.
    unclear = [v for v in values if parse_date(v, True) != parse_date(v, False)]
    example = next((v for v in unclear if parse_date(v, month_first)), None)
    updated = sum(1 for r in checked.rows if r["code"] in known.customer_ids) if checked and kind == "customers" else 0
    samples = {}
    for place, column in enumerate(table.columns):
        filled = (cells[place] for _, cells in table.rows if place < len(cells) and cells[place])
        samples[column] = [value[:40] for _, value in zip(range(2), filled)]
    return {
        "columns": table.columns,
        "samples": samples,
        "fields": [{"key": f.key, "label": f.label, "help": f.help, "required": f.required} for f in FIELDS[kind]],
        "mapping": mapping,
        "missing": missing,
        "rows": len(table.rows),
        "good_rows": len(checked.rows) if checked else 0,
        "bad_rows": checked.bad_rows if checked else 0,
        "new_customers": len(checked.rows) - updated if checked and kind == "customers" else 0,
        "updated_customers": updated,
        "problems": [vars(p) for p in checked.problems] if checked else [],
        "plans": [
            {"name": name, "customers": count, "plan": plans.get(name) or suggest_plan(name)}
            for name, count in checked.plans.most_common(50)
        ] if checked else [],
        "date_order": "month" if month_first else "day",
        "date_order_sure": guess is not None,
        "date_example": {"text": example, "date": parse_date(example, month_first).isoformat()} if example else None,
    }


# Saving ----------------------------------------------------------------------------------------


def _is_invented(email: str) -> bool:
    """Real addresses never end in .example, which is reserved for made-up ones, as in our sample files."""
    return email.lower().endswith(".example")


def _save_customers(session: Session, organization_id: int, rows: list[dict], known: Known) -> dict:
    new = [r for r in rows if r["code"] not in known.customer_ids]
    changed = [r for r in rows if r["code"] in known.customer_ids]
    left = lambda r: r["cancelled_date"] if "cancelled_date" in r else known.left.get(r["code"])
    status = lambda r: "cancelled" if left(r) else "active"

    if new:
        ids = reserve_ids(session, "customers", len(new))
        copy(session, "customers", "id, organization_id, code, name, company, email, city, industry, status, signup_date, cancelled_date, is_synthetic", [
            (id_, organization_id, r["code"], r["name"], r.get("company") or None, r.get("email", ""), r.get("city") or None, r.get("industry") or None, status(r),
             r["signup_date"], left(r), _is_invented(r.get("email", "")))
            for id_, r in zip(ids, new)
        ])
        copy(session, "subscriptions", "customer_id, plan, billing_cycle, seats, mrr, start_date, end_date", [
            (id_, r["plan"], r.get("billing_cycle", "Monthly"), r.get("seats", 1), r["mrr"], r["signup_date"], left(r)) for id_, r in zip(ids, new)
        ])

    if changed:
        # Columns that aren't in the file keep their saved values. Every row of a file has the same columns.
        customer_keys = [key for key in ("name", "company", "email", "city", "industry", "signup_date") if key in changed[0]]
        plan_keys = [key for key in ("plan", "billing_cycle", "seats", "mrr") if key in changed[0]]
        ids = {r["code"]: known.customer_ids[r["code"]] for r in changed}
        customers = Customer.__table__
        subscriptions = Subscription.__table__
        session.execute(
            update(customers).where(customers.c.id == bindparam("b_id"))
            .values({**{key: bindparam(f"b_{key}") for key in customer_keys}, "status": bindparam("b_status"), "cancelled_date": bindparam("b_left"), "updated_at": func.now()}),
            [{"b_id": ids[r["code"]], "b_status": status(r), "b_left": left(r), **{f"b_{k}": (r[k] or None) if k in ("company", "city", "industry") else r[k] for k in customer_keys}} for r in changed],
        )
        # Imported customers have a single subscription, from the day they joined.
        session.execute(
            update(subscriptions).where(subscriptions.c.customer_id == bindparam("b_id"))
            .values({**{key: bindparam(f"b_{key}") for key in plan_keys}, "start_date": bindparam("b_start"), "end_date": bindparam("b_left"), "updated_at": func.now()}),
            [{"b_id": ids[r["code"]], "b_start": r["signup_date"], "b_left": left(r), **{f"b_{k}": r[k] for k in plan_keys}} for r in changed],
        )
        if "email" in changed[0]:
            session.execute(text("UPDATE customers SET is_synthetic = (lower(email) LIKE '%.example') WHERE organization_id = :org"), {"org": organization_id})
    return {"created": len(new), "updated": len(changed)}


def _start_of(day: date) -> datetime:
    return datetime.combine(day, time(0, tzinfo=timezone.utc))


def _save_events(session: Session, kind: str, rows: list[dict]) -> None:
    event = "session" if kind == "usage" else "support_ticket"
    first, last = min(r["date"] for r in rows), max(r["date"] for r in rows)
    session.execute(delete(UsageEvent).where(
        UsageEvent.customer_id.in_({r["customer_id"] for r in rows}), UsageEvent.event_type == event,
        UsageEvent.occurred_at >= _start_of(first), UsageEvent.occurred_at < _start_of(last + timedelta(days=1)),
    ))
    copy(session, "usage_events", "customer_id, event_type, occurred_at, quantity", [
        (r["customer_id"], event, datetime.combine(r["date"], NOON), r.get("quantity", 1)) for r in rows if r.get("quantity", 1)
    ])


def group_into_bills(attempts: list[tuple[date, bool, Decimal]]) -> list[list[tuple[date, bool, Decimal]]]:
    """Puts one customer's payments into bills: same-day payments together, and a failed one with its retries."""
    bills: list[list[tuple[date, bool, Decimal]]] = []
    # False sorts first, so on one day the failed try comes before the payment that worked.
    for attempt in sorted(attempts):
        day, _, amount = attempt
        bill = bills[-1] if bills else None
        unpaid = bill and not any(paid for _, paid, _ in bill)
        if bill and (day == bill[0][0] or (unpaid and amount == bill[-1][2] and (day - bill[-1][0]).days <= RETRY_DAYS)):
            bill.append(attempt)
        else:
            bills.append([attempt])
    return bills


def _save_payments(session: Session, rows: list[dict]) -> None:
    """Rebuilds the bills of every customer in the file, from their saved payments and the new ones."""
    first, last = min(r["date"] for r in rows), max(r["date"] for r in rows)
    attempts: dict[int, list[tuple[date, bool, Decimal]]] = {r["customer_id"]: [] for r in rows}
    saved = session.execute(
        select(Invoice.customer_id, Payment.attempted_at, Payment.status, Payment.amount).join(Payment, Payment.invoice_id == Invoice.id)
        .where(Invoice.customer_id.in_(attempts))
    )
    for customer_id, at, status, amount in saved:
        day = at.astimezone(timezone.utc).date()
        if not first <= day <= last:
            attempts[customer_id].append((day, status == "succeeded", amount))
    for r in rows:
        attempts[r["customer_id"]].append((r["date"], r["succeeded"], r["amount"]))
    session.execute(delete(Invoice).where(Invoice.customer_id.in_(attempts)))

    plans = {customer_id: (id_, cycle, end) for customer_id, id_, cycle, end in session.execute(
        select(Subscription.customer_id, Subscription.id, Subscription.billing_cycle, Subscription.end_date).where(Subscription.customer_id.in_(attempts)))}
    bills = [(customer_id, bill) for customer_id, tries in attempts.items() for bill in group_into_bills(tries)]
    invoices, payments = [], []
    for invoice_id, (customer_id, bill) in zip(reserve_ids(session, "invoices", len(bills)), bills):
        subscription_id, cycle, end = plans[customer_id]
        paid = [(day, amount) for day, succeeded, amount in bill if succeeded]
        status = "paid" if paid else "void" if end else "open"
        start = bill[0][0]
        invoices.append((invoice_id, customer_id, subscription_id, sum(a for _, a in paid) if paid else bill[-1][2], status, start,
                         start + timedelta(days=365 if cycle == "Annual" else 30), start, datetime.combine(paid[-1][0], NOON) if paid else None))
        payments += [(invoice_id, amount, "succeeded" if succeeded else "failed", datetime.combine(day, NOON)) for day, succeeded, amount in bill]
    copy(session, "invoices", "id, customer_id, subscription_id, amount, status, period_start, period_end, issued_date, paid_at", invoices)
    copy(session, "payments", "invoice_id, amount, status, attempted_at", payments)


def newest_day(session: Session, organization_id: int) -> date:
    """The day figures are worked out for: the day after the newest record, so an older export isn't read as everyone going quiet."""
    mine = Customer.organization_id == organization_id
    events = [
        session.scalar(select(func.max(UsageEvent.occurred_at)).join(Customer, Customer.id == UsageEvent.customer_id).where(mine)),
        session.scalar(select(func.max(Payment.attempted_at)).join(Invoice, Invoice.id == Payment.invoice_id).join(Customer, Customer.id == Invoice.customer_id).where(mine)),
    ]
    days = [at.astimezone(timezone.utc).date() for at in events if at]
    if not days:
        return today()
    days += [d for d in session.execute(select(func.max(Customer.signup_date), func.max(Customer.cancelled_date)).where(mine)).one() if d]
    return min(max(days) + timedelta(days=1), today())


def _refresh(session: Session, organization_id: int) -> None:
    """Brings everything worked out from the data up to date."""
    session.execute(text("""
        UPDATE invoices i SET status = CASE WHEN c.cancelled_date IS NULL THEN 'open' ELSE 'void' END
        FROM customers c WHERE c.id = i.customer_id AND c.organization_id = :org AND i.status <> 'paid'
    """), {"org": organization_id})
    session.execute(text("""
        UPDATE customers c SET status = CASE
            WHEN c.cancelled_date IS NOT NULL THEN 'cancelled'
            WHEN (SELECT i.status FROM invoices i WHERE i.customer_id = c.id ORDER BY i.issued_date DESC LIMIT 1) = 'open' THEN 'past_due'
            ELSE 'active' END
        WHERE c.organization_id = :org
    """), {"org": organization_id})
    session.execute(delete(CustomerFeature).where(CustomerFeature.customer_id.in_(select(Customer.id).where(Customer.organization_id == organization_id))))
    day = newest_day(session, organization_id)
    build_customer_features(session, organization_id, day)
    if session.scalar(select(ModelRun.id).where(ModelRun.organization_id == organization_id, ModelRun.status == "deployed").limit(1)):
        # Imported here because the training packages take a moment to load.
        from app.ml.deploy import rescore

        rescore(session, organization_id, day)


def save_file(session: Session, organization: Organization, user: User, kind: str, name: str, data: bytes, mapping: dict | None, plans: dict[str, str], date_order: str) -> dict:
    """Saves the good rows and leaves out the bad ones. The caller commits."""
    _lock(session, organization.id)
    _, known, _, missing, _, _, _, _, checked = _check(session, organization.id, kind, data, mapping, plans, date_order)
    if missing:
        raise FileError(f"Choose a column for: {', '.join(missing)}.")
    if not checked.rows:
        raise FileError("No row in this file can be saved. Fix the problems in the list, then upload it again.")
    result = {"saved": len(checked.rows), "skipped": checked.bad_rows, "created": 0, "updated": 0}
    if kind == "customers":
        result |= _save_customers(session, organization.id, checked.rows, known)
    elif kind == "payments":
        _save_payments(session, checked.rows)
    else:
        _save_events(session, kind, checked.rows)
    _refresh(session, organization.id)
    log(session, organization.id, user, "data.imported", kind, None, {"file": "".join(c for c in name.replace("\\", "/").split("/")[-1] if c.isprintable())[:120], **result})
    return result


# Overview and starting over --------------------------------------------------------------------


def overview(session: Session, organization: Organization) -> dict:
    org = organization.id
    mine = Customer.organization_id == org
    total, joined, left = session.execute(select(func.count(), func.min(Customer.signup_date), func.max(Customer.signup_date)).where(mine)).one()
    files = [{"kind": "customers", "rows": total, "customers": total, "first": joined, "last": left}]
    for kind, event in (("usage", "session"), ("tickets", "support_ticket")):
        row = session.execute(
            select(func.count(), func.count(UsageEvent.customer_id.distinct()), func.min(UsageEvent.occurred_at), func.max(UsageEvent.occurred_at))
            .join(Customer, Customer.id == UsageEvent.customer_id).where(mine, UsageEvent.event_type == event)
        ).one()
        files.append({"kind": kind, "rows": row[0], "customers": row[1], "first": row[2], "last": row[3]})
    row = session.execute(
        select(func.count(), func.count(Invoice.customer_id.distinct()), func.min(Payment.attempted_at), func.max(Payment.attempted_at))
        .select_from(Payment).join(Invoice, Invoice.id == Payment.invoice_id).join(Customer, Customer.id == Invoice.customer_id).where(mine)
    ).one()
    files.insert(2, {"kind": "payments", "rows": row[0], "customers": row[1], "first": row[2], "last": row[3]})
    for f in files:
        for key in ("first", "last"):
            if isinstance(f[key], datetime):
                f[key] = f[key].astimezone(timezone.utc).date()

    as_of = as_of_date(session, org)
    usage = files[1]
    warnings = []
    if total and not usage["rows"]:
        warnings.append("Without a usage file, engagement shows as 0 for everyone, and leaving risk can only use payments and tickets.")
    elif total and usage["last"] and (as_of - usage["last"]).days > 14:
        warnings.append(f"The usage file ends on {usage['last'].day} {usage['last']:%b %Y}, long before your other files. Customers look inactive until you add newer usage.")

    deployed = {(run.model_type.value if hasattr(run.model_type, "value") else run.model_type): run for run in
                session.scalars(select(ModelRun).where(ModelRun.organization_id == org, ModelRun.status == "deployed"))}
    source = lambda kind: {"version": deployed[kind].version, "trained_on": (deployed[kind].finished_at or deployed[kind].started_at).date()} if kind in deployed else None
    return {
        "is_demo": is_demo(organization), "as_of": as_of if total else None, "files": files, "warnings": warnings,
        "churn_model": source("churn"), "ltv_model": source("ltv"),
    }


def delete_everything(session: Session, organization: Organization, user: User) -> list[Path]:
    """Removes the company's customers and all that hangs on them. Accounts and settings stay.

    Returns the model files, which the caller deletes once the change is committed.
    """
    _lock(session, organization.id)
    paths = [_ROOT / p for p in session.scalars(select(ModelRun.artifact_path).where(ModelRun.organization_id == organization.id)) if p]
    count = session.scalar(select(func.count()).select_from(Customer).where(Customer.organization_id == organization.id))
    runs = select(ModelRun.id).where(ModelRun.organization_id == organization.id)
    for table in (ChurnPrediction, LtvPrediction):
        session.execute(delete(table).where(table.model_run_id.in_(runs)))
    for table in (Campaign, DashboardInsight, ModelRun, Customer):
        session.execute(delete(table).where(table.organization_id == organization.id))
    log(session, organization.id, user, "data.deleted", "customers", None, {"customers": count})
    return paths
