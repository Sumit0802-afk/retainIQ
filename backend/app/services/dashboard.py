"""Everything on the dashboard, for one company and one set of filters.

Built on the same snapshot and Metrics as the other pages, so the figures agree with them. The filters only narrow down which
customers count. A comparison that the data can't support is left empty, never estimated.
"""

from bisect import bisect_left
from dataclasses import dataclass, replace
from datetime import date, timedelta

import numpy as np
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Campaign, CampaignAssignment, CampaignOutcome
from app.services.analytics import AT_RISK, BANDS, HIGH_VALUE, PLANS, SEGMENT_RULES, Metrics, average, day_label, remembered, total
from app.services.formatting import day_label_long
from app.services.health import PARTS, health_band, part_scores, total_score, used_parts
from app.services.history import History
from app.services.scoring import monthly_churn_from
from app.services.simulate import DEFAULT_INPUTS, simulate
from app.services.snapshot import CustomerRecord, Snapshot

HIGH_RISK = 0.35
PRESETS = {"7d": 7, "30d": 30, "90d": 90, "12m": 365}
MAX_DAILY = 366
MAX_WEEKLY = 1100
COHORTS = 12
# Months of 30 days, as everywhere a score is turned into a monthly rate.
FORECAST_MONTHS = 12
# Filtered copies kept per company.
MAX_VIEWS = 24

ALL = "all"


@dataclass(frozen=True)
class Filters:
    range: str = "90d"
    # Only with range "custom". Both days are included.
    start: date | None = None
    end: date | None = None
    interval: str = "auto"
    plan: str | None = None
    segment: str | None = None
    risk: str | None = None
    industry: str | None = None
    # Monthly revenue in INR: from `min_revenue`, and below `max_revenue`.
    min_revenue: float | None = None
    max_revenue: float | None = None

    @property
    def customer_part(self) -> tuple:
        return (self.plan, self.segment, self.risk, self.industry, self.min_revenue, self.max_revenue)

    @property
    def scope(self) -> str:
        """The filters as text. The interval only changes how charts are drawn, so it doesn't count."""
        values = {"range": self.range, "from": self.start, "to": self.end, "plan": self.plan, "segment": self.segment, "risk": self.risk,
                  "industry": self.industry, "min": self.min_revenue, "max": self.max_revenue}
        return "&".join(f"{key}={value}" for key, value in values.items() if value is not None)


def is_high(c: CustomerRecord) -> bool:
    return c.churn_probability >= HIGH_RISK


def is_medium(c: CustomerRecord) -> bool:
    return AT_RISK <= c.churn_probability < HIGH_RISK


def is_low(c: CustomerRecord) -> bool:
    return c.churn_probability < AT_RISK


def is_active(c: CustomerRecord) -> bool:
    return c.sessions30d > 0


def usage_is_falling(c: CustomerRecord) -> bool:
    """The same rule as the "Falling usage" factor in scoring.py."""
    return c.sessions_previous30d >= 8 and c.sessions30d < 0.6 * c.sessions_previous30d


def expected_loss(c: CustomerRecord) -> float:
    """Revenue at risk: the chance of leaving times what the customer pays a month. The AI Assistant uses the same."""
    return 0.0 if c.cancelled_date else c.churn_probability * c.mrr


def main_driver(c: CustomerRecord) -> dict | None:
    return next((d for d in c.risk_drivers if d["label"] != "Base rate"), None)


NEXT_STEPS = {
    "Failed payments": "Help them update their payment method",
    "Support tickets": "Call about their support tickets",
    "Low engagement": "Offer a setup session",
    "Falling usage": "Ask what changed in how they use it",
    "Inactivity": "Send a check-in message",
    "Account age": "Check that their onboarding is complete",
    "Plan": "Review whether their plan still fits",
    "Billing": "Talk about their billing cycle",
    "Account size": "Review the account with its owner",
}


def next_step(c: CustomerRecord) -> str:
    if c.cancelled_date:
        return "Already cancelled"
    if c.churn_probability < AT_RISK:
        return "Nothing needed now"
    driver = main_driver(c)
    return NEXT_STEPS.get(driver["label"], "Contact them") if driver else "Contact them"


def ratio(now: float, then: float) -> float | None:
    return now / then - 1 if then else None


_PAYMENTS = text("""
SELECT day, SUM(amount) FILTER (WHERE paid) AS collected, SUM(amount) FILTER (WHERE paid AND failed_before) AS recovered,
    COUNT(*) FILTER (WHERE paid) AS paid, COUNT(*) FILTER (WHERE NOT paid) AS failed
FROM (
    SELECT (y.attempted_at AT TIME ZONE 'UTC')::date AS day, y.amount, y.status = 'succeeded' AS paid,
        COALESCE(BOOL_OR(y.status = 'failed') OVER (PARTITION BY y.invoice_id ORDER BY y.attempted_at, y.id ROWS UNBOUNDED PRECEDING), false) AS failed_before
    FROM customers c JOIN invoices i ON i.customer_id = c.id JOIN payments y ON y.invoice_id = i.id
    WHERE c.organization_id = :org AND (CAST(:ids AS bigint[]) IS NULL OR c.id = ANY(CAST(:ids AS bigint[])))
) attempts
WHERE day <= :as_of GROUP BY day ORDER BY day
""")

NO_PAYMENTS = {"collected": 0.0, "recovered": 0.0, "paid": 0, "failed": 0}


@dataclass
class Bucket:
    # A bucket covers the days after `start`, up to and including `end`.
    start: int
    end: int
    label: str
    partial: bool

    @property
    def period(self) -> str:
        first, last = self.start + 1, self.end
        return day_label_long(date.fromordinal(last)) if first == last else f"{day_label(first)} to {day_label_long(date.fromordinal(last))}"


def _start_of_next(day: date, interval: str) -> date:
    if interval == "month":
        return date(day.year + day.month // 12, day.month % 12 + 1, 1)
    return date(day.year + 1, 1, 1)


def make_buckets(start: int, end: int, interval: str) -> list[Bucket]:
    if interval in ("day", "week"):
        step = 1 if interval == "day" else 7
        # Counted back from the last day, so the newest week is always a whole one.
        ends = list(range(end, start, -step))[::-1]
        return [Bucket(max(start, e - step), e, day_label(e), e - step < start) for e in ends]
    buckets, first = [], date.fromordinal(start + 1)
    last = date.fromordinal(end)
    while first <= last:
        following = _start_of_next(first, interval)
        close = min(last, following - timedelta(days=1))
        whole = close + timedelta(days=1) == following and first.day == 1 and (interval == "month" or first.month == 1)
        label = f"{first:%b} '{first:%y}" if interval == "month" else str(first.year)
        buckets.append(Bucket(first.toordinal() - 1, close.toordinal(), label, not whole))
        first = following
    return buckets


def pick_interval(wanted: str, days: int) -> str:
    if wanted == "auto":
        return "day" if days <= 14 else "week" if days <= 120 else "month"
    # So many points could not be told apart, and would slow the page down.
    if wanted == "day" and days > MAX_DAILY:
        wanted = "week"
    if wanted == "week" and days > MAX_WEEKLY:
        wanted = "month"
    return wanted


class CustomerGroup:
    """The customers that pass the filters, whatever the dates. Kept until the snapshot changes."""

    def __init__(self, base: Metrics, filters: Filters):
        rule = next((s["test"] for s in SEGMENT_RULES if s["id"] == filters.segment), None)
        risks = {"high": is_high, "medium": is_medium, "low": is_low}
        customers = [
            c for c in base.all
            if (filters.plan is None or c.plan == filters.plan)
            and (rule is None or rule(c))
            and (filters.risk is None or risks[filters.risk](c))
            and (filters.industry is None or c.industry == filters.industry)
            and (filters.min_revenue is None or c.mrr >= filters.min_revenue)
            and (filters.max_revenue is None or c.mrr < filters.max_revenue)
        ]
        self.base = base
        self.is_everyone = len(customers) == len(base.all)
        self.snapshot: Snapshot = base.snapshot if self.is_everyone else replace(base.snapshot, customers=customers)
        self.metrics = base if self.is_everyone else Metrics(self.snapshot)
        self.first_day = min((c.signup for c in base.all), default=base.today)
        self._memo: dict = {}

    @property
    def ids(self) -> list[int] | None:
        return None if self.is_everyone else [c.db_id for c in self.snapshot.customers]

    @remembered
    def id_array(self) -> np.ndarray | None:
        return None if self.is_everyone else np.array(self.ids, dtype=np.int64)

    def payments(self, session: Session) -> tuple[list[int], list[dict]]:
        """Collected, recovered and failed payments per day. Read from the database once per group."""
        if "payments" not in self._memo:
            rows = session.execute(_PAYMENTS, {"org": self.snapshot.organization_id, "ids": self.ids, "as_of": self.snapshot.as_of}).mappings().all()
            days = [r["day"].toordinal() for r in rows]
            values = [{"collected": float(r["collected"] or 0), "recovered": float(r["recovered"] or 0), "paid": r["paid"], "failed": r["failed"]} for r in rows]
            self._memo["payments"] = (days, values)
        return self._memo["payments"]

    @remembered
    def health_parts(self) -> dict[str, np.ndarray]:
        c = self.metrics.current
        return part_scores([x.engagement for x in c], [x.sessions30d for x in c], [x.sessions_previous30d for x in c],
                           [x.last_active_days for x in c], [x.payment_failures90d for x in c], [x.support_tickets90d for x in c])

    @remembered
    def health_known(self) -> bool:
        """False while only a list of customers was added. Everyone would look perfectly healthy, which nobody knows."""
        return self.snapshot.has_usage or any(c.revenue_to_date > 0 or c.payment_failures90d or c.support_tickets90d for c in self.base.all)

    @remembered
    def health(self) -> dict[int, int]:
        """Health of every current customer, by database id."""
        scores = total_score(self.health_parts(), self.snapshot.has_usage)
        return {c.db_id: int(s) for c, s in zip(self.metrics.current, scores)}


def _saved_view(base: Metrics, key: tuple, build):
    if key not in base.views:
        base.views[key] = build()
        while len(base.views) > MAX_VIEWS:
            base.views.popitem(last=False)
    return base.views[key]


def customer_group(base: Metrics, filters: Filters) -> CustomerGroup:
    return _saved_view(base, ("group", *filters.customer_part), lambda: CustomerGroup(base, filters))


class Dashboard:
    """One request's view: a group of customers, and the dates to look at."""

    def __init__(self, base: Metrics, filters: Filters):
        self.filters = filters
        self.group = customer_group(base, filters)
        self.metrics = self.group.metrics
        self.snapshot = self.group.snapshot
        self.today = base.today
        self.end = min(filters.end.toordinal(), self.today) if filters.range == "custom" and filters.end else self.today
        if filters.range == "custom":
            self.start = (filters.start.toordinal() if filters.start else self.group.first_day) - 1
        elif filters.range == ALL:
            self.start = self.group.first_day - 1
        else:
            self.start = self.end - PRESETS[filters.range]
        self.start = min(self.start, self.end - 1)
        self.days = self.end - self.start
        # The period of the same length just before.
        self.before = self.start - self.days
        self.interval = pick_interval(filters.interval, self.days)
        self.buckets = make_buckets(self.start, self.end, self.interval)
        self.has_previous = self.group.first_day <= self.before + 1
        self.index = self.metrics.index()

    # Figures for a stretch of time ------------------------------------------------------------

    def rate(self, start: float, end: float, plan: str | None = None) -> float | None:
        """Monthly leaving rate, or None when there was nobody who could leave."""
        return self.metrics.churn_rate_between(start, end, plan) if self.metrics.index(plan).active_count(start) > 0 else None

    def kept(self, start: float, end: float, plan: str | None = None) -> float | None:
        """The share of customers at the start who were still there at the end."""
        index = self.metrics.index(plan)
        opening = index.active_count(start)
        return 1 - sum(1 for c in index.cancelled_between(start, end) if c.signup <= start) / opening if opening > 0 else None

    def revenue_kept(self, start: float, end: float) -> float | None:
        opening = self.index.active_mrr(start)
        return 1 - sum(c.mrr for c in self.index.cancelled_between(start, end) if c.signup <= start) / opening if opening > 0.005 else None

    def lost_mrr(self, start: float, end: float) -> float:
        return total(self.index.cancelled_between(start, end), lambda c: c.mrr)

    def new_mrr(self, start: float, end: float) -> float:
        return self.index.signup_mrr[self.index._counts(end)[0]] - self.index.signup_mrr[self.index._counts(start)[0]]

    def paid_between(self, session: Session, start: int, end: int) -> dict:
        days, values = self.group.payments(session)
        chosen = values[bisect_left(days, start + 1):bisect_left(days, end + 1)]
        return {key: sum(v[key] for v in chosen) for key in NO_PAYMENTS}

    # KPI cards --------------------------------------------------------------------------------

    def _trend_days(self) -> list[int]:
        count = min(12, self.days + 1)
        return sorted({round(self.start + i * self.days / (count - 1)) for i in range(count)})

    def _trend(self, value) -> list[dict]:
        points = [(day, value(day)) for day in self._trend_days()]
        return [{"date": date.fromordinal(d).isoformat(), "label": day_label(d), "value": v} for d, v in points if v is not None]

    def _by_plan(self, value) -> list[dict]:
        return [{"label": plan, "value": value(plan)} for plan in PLANS]

    def _level(self, id_: str, label: str, format_: str, value, by_plan, note: str) -> dict:
        """A figure that has a value on every day, such as the number of customers."""
        existed = self.index.active_count(self.start) > 0
        now, then = value(self.end), value(self.start) if existed else None
        return self._kpi(id_, label, now, format_, note, previous=then, change=ratio(now, then) if then else None,
                         compared_to=day_label_long(date.fromordinal(self.start)) if then else None,
                         trend=self._trend(lambda d: value(d) if self.index.active_count(d) > 0 else None), by_plan=self._by_plan(by_plan))

    @staticmethod
    def _kpi(id_, label, value, format_, note, *, previous=None, change=None, unit="%", compared_to=None, higher=True, trend=(), by_plan=(), history=False, missing=None) -> dict:
        return {
            "id": id_, "label": label, "value": value, "format": format_, "note": note, "previous": previous, "change": change, "change_unit": unit,
            "compared_to": compared_to, "higher_is_better": higher, "trend": list(trend), "by_plan": list(by_plan), "needs_history": history, "missing": missing,
        }

    def kpis(self, saved: dict) -> list[dict]:
        current = self.metrics.current
        group = lambda plan: [c for c in current if c.plan == plan]
        plan_index = self.metrics.index
        count = lambda test: sum(1 for c in current if test(c))
        kept, kept_before = self.kept(self.start, self.end), self.kept(self.before, self.start) if self.has_previous else None
        now = f"Scored on {day_label_long(self.snapshot.as_of)}."
        scored = lambda id_, label, value, format_, note, by_plan, **more: self._kpi(
            id_, label, value if current else None, format_, f"{note} {now}", history=True, by_plan=self._by_plan(by_plan), missing=None if current else "No current customers match", **more)
        no_usage = None if self.snapshot.has_usage else "Import a usage file to see this"
        active = scored("active", "Active customers", count(is_active), "number", "Used your product at least once in the last 30 days.",
                        lambda p: sum(1 for c in group(p) if is_active(c)))
        if no_usage:
            active |= {"value": None, "missing": no_usage, "needs_history": False}
        return [
            self._level("customers", "Total customers", "number", self.index.active_count, lambda p: plan_index(p).active_count(self.end),
                        "Everyone who has joined and not cancelled."),
            active,
            scored("high-risk", "High risk", count(is_high), "number", "Leaving risk of 35% or more. Includes critical risk, which starts at 60%.", lambda p: sum(1 for c in group(p) if is_high(c)), higher=False),
            scored("medium-risk", "Medium risk", count(is_medium), "number", "Leaving risk from 15% to 35%.", lambda p: sum(1 for c in group(p) if is_medium(c)), higher=False),
            scored("low-risk", "Low risk", count(is_low), "number", "Leaving risk under 15%.", lambda p: sum(1 for c in group(p) if is_low(c))),
            scored("predicted-churn", "Predicted churn rate", average(current, lambda c: c.churn_probability), "percent", "The average chance that a current customer leaves in the next 30 days.",
                   lambda p: average(group(p), lambda c: c.churn_probability), unit="pts", higher=False),
            scored("revenue-at-risk", "Revenue at risk", total(current, expected_loss), "currency", "Each customer's leaving risk times their monthly revenue, added up.",
                   lambda p: total(group(p), expected_loss), higher=False),
            scored("ltv", "Average LTV", average(current, lambda c: c.ltv), "currency", "Paid so far, plus expected revenue over the next 12 months.", lambda p: average(group(p), lambda c: c.ltv)),
            self._kpi("retention", "Retention rate", kept, "percent", f"Of the customers you had on {day_label_long(date.fromordinal(self.start))}, the share who were still with you on {day_label_long(date.fromordinal(self.end))}.",
                      previous=kept_before, change=kept - kept_before if kept is not None and kept_before is not None else None, unit="pts",
                      compared_to="the period before" if kept_before is not None else None,
                      trend=self._trend(lambda d: self.kept(d - 30, d)), by_plan=self._by_plan(lambda p: self.kept(self.start, self.end, p)),
                      missing=None if kept is not None else "No customers at the start of this period"),
            self._level("mrr", "Monthly recurring revenue", "currency", self.index.active_mrr, lambda p: plan_index(p).active_mrr(self.end), "What current customers pay each month. Yearly plans count as a twelfth."),
            self._level("arr", "Annual recurring revenue", "currency", lambda d: self.index.active_mrr(d) * 12, lambda p: plan_index(p).active_mrr(self.end) * 12, "Monthly recurring revenue times 12."),
            self._kpi("saved", "Customers saved", saved["now"], "number", "Customers kept by campaigns, beyond the holdout group's rate. Counted when a campaign's results are measured in this period.",
                      previous=saved["before"], change=ratio(saved["now"], saved["before"]) if saved["now"] is not None and saved["before"] else None,
                      compared_to="the period before" if saved["before"] else None, missing=None if saved["now"] is not None else "No campaign results measured yet"),
        ]

    def saved_customers(self, session: Session) -> dict:
        """Measured the same way as on the Campaigns page, but only where a holdout group makes the comparison possible."""
        rows = session.execute(
            select(CampaignAssignment.campaign_id, CampaignAssignment.assignment_group, CampaignAssignment.contacted_at, CampaignAssignment.customer_id, CampaignOutcome.retained, CampaignOutcome.measured_at)
            .join(CampaignOutcome, CampaignOutcome.assignment_id == CampaignAssignment.id).join(Campaign, Campaign.id == CampaignAssignment.campaign_id)
            .where(Campaign.organization_id == self.snapshot.organization_id, CampaignOutcome.retained.is_not(None), CampaignOutcome.measured_at.is_not(None))
        ).all()
        if not self.group.is_everyone:
            ids = set(self.group.ids or [])
            rows = [r for r in rows if r.customer_id in ids]

        def between(start: int, end: int) -> int | None:
            campaigns: dict[int, tuple[list, list]] = {}
            for r in rows:
                if not start < r.measured_at.date().toordinal() <= end:
                    continue
                treated, holdout = campaigns.setdefault(r.campaign_id, ([], []))
                if getattr(r.assignment_group, "value", r.assignment_group) == "holdout":
                    holdout.append(r.retained)
                elif r.contacted_at is not None:
                    treated.append(r.retained)
            measured = [(t, h) for t, h in campaigns.values() if t and h]
            return sum(max(0, round(len(t) * (sum(t) / len(t) - sum(h) / len(h)))) for t, h in measured) if measured else None

        return {"now": between(self.start, self.end), "before": between(self.before, self.start)}

    # Charts -----------------------------------------------------------------------------------

    def timeline(self, session: Session) -> list[dict]:
        points = []
        for b in self.buckets:
            paid = self.paid_between(session, b.start, b.end)
            new, lost = self.new_mrr(b.start, b.end), self.lost_mrr(b.start, b.end)
            points.append({
                "label": b.label, "period": b.period, "partial": b.partial, "start": date.fromordinal(b.start + 1).isoformat(), "end": date.fromordinal(b.end).isoformat(),
                "customers": self.index.active_count(b.end), "new_customers": self.index.signups_between(b.start, b.end),
                "lost_customers": len(self.index.cancelled_between(b.start, b.end)), "mrr": self.index.active_mrr(b.end), "new_mrr": new, "lost_mrr": lost, "net_mrr": new - lost,
                # Over the 30 days up to the end of the bucket, so that every interval shows the same measure.
                "churn_rate": self.rate(b.end - 30, b.end), "retention": self.kept(b.end - 30, b.end), "revenue_retention": self.revenue_kept(b.end - 30, b.end),
                **paid,
            })
        return points

    def risk_bands(self) -> list[dict]:
        bands = []
        for band in BANDS:
            group = [c for c in self.metrics.current if c.risk_band == band]
            bands.append({"band": band, "customers": len(group), "mrr": total(group, lambda c: c.mrr), "revenue_at_risk": total(group, expected_loss)})
        return bands

    def segments(self) -> list[dict]:
        return [
            {**{key: s[key] for key in ("id", "name", "group", "rule", "customers", "share", "mrr", "average_ltv", "average_risk", "average_engagement")},
             "revenue_at_risk": total(self.metrics.segment_members(s["id"]), expected_loss)}
            for s in self.metrics.segments()
        ]

    def cohorts(self) -> list[dict]:
        """Customers grouped by the month they joined, and the share still there after 1, 2, 3 ... months of 30 days."""
        last = date.fromordinal(self.end).replace(day=1)
        rows = []
        for back in range(COHORTS - 1, -1, -1):
            number = last.year * 12 + last.month - 1 - back
            first = date(number // 12, number % 12 + 1, 1)
            close = min(self.end, _start_of_next(first, "month").toordinal() - 1)
            members = [c for c in self.metrics.all if first.toordinal() <= c.signup <= close]
            if not members:
                continue
            rates = []
            for month in range(1, COHORTS):
                # Shown once even the newest member could have reached that age.
                if close + 30 * month > self.end:
                    break
                rates.append(sum(1 for c in members if c.cancelled > c.signup + 30 * month) / len(members))
            rows.append({"label": f"{first:%b} {first.year}", "start": first.isoformat(), "end": date.fromordinal(close).isoformat(), "customers": len(members), "rates": rates})
        return rows

    # Revenue ----------------------------------------------------------------------------------

    def forecast(self) -> dict:
        """Today's customers only: what they would pay if each left at the rate their score implies."""
        paying = [c for c in self.metrics.current if c.mrr > 0]
        keep = np.array([1 - monthly_churn_from(c.churn_probability) for c in paying])
        mrr = np.array([c.mrr for c in paying])
        pool = self.metrics.simulation_pool(DEFAULT_INPUTS["minimum_band"])
        campaign = simulate(pool)["months"]
        months = []
        for m in range(1, FORECAST_MONTHS + 1):
            expected = float((mrr * keep**m).sum())
            months.append({"label": day_label(self.today + 30 * m), "expected": expected, "nobody_leaves": float(mrr.sum()),
                           "with_campaign": expected + campaign[m - 1]["scenario"] - campaign[m - 1]["baseline"]})
        past = []
        for back in range(5, 0, -1):
            day = self.today - 30 * back
            if self.index.active_count(day) > 0:
                past.append({"label": day_label(day), "actual": self.index.active_mrr(day)})
        past.append({"label": "Now", "actual": self.index.active_mrr(self.today)})
        return {"past": past, "months": months, "campaign_customers": pool["customers"]}

    def revenue(self, session: Session) -> dict:
        now, before = self.paid_between(session, self.start, self.end), self.paid_between(session, self.before, self.start)
        days, _ = self.group.payments(session)
        paid_history = bool(days) and self.has_previous and days[0] <= self.before + 31
        current = self.metrics.current
        previous = lambda value, known: value if known else None
        rows = [
            ("collected", "Collected", now["collected"], previous(before["collected"], paid_history), True),
            ("new", "New monthly revenue", self.new_mrr(self.start, self.end), previous(self.new_mrr(self.before, self.start), self.has_previous), True),
            ("lost", "Monthly revenue lost", self.lost_mrr(self.start, self.end), previous(self.lost_mrr(self.before, self.start), self.has_previous), False),
            ("recovered", "Recovered after a failed payment", now["recovered"], previous(before["recovered"], paid_history), True),
        ]
        return {
            "has_payments": bool(days),
            "at_risk": total(current, expected_loss),
            "predicted": total(current, lambda c: c.predicted_ltv),
            "mrr": self.index.active_mrr(self.end), "arr": self.index.active_mrr(self.end) * 12,
            "lifetime": total(self.metrics.all, lambda c: c.revenue_to_date),
            "comparison": [
                {"id": id_, "label": label, "value": value, "previous": then, "change": ratio(value, then) if then else None, "higher_is_better": higher}
                for id_, label, value, then, higher in rows
            ],
            "forecast": self.forecast(),
        }

    # Health -----------------------------------------------------------------------------------

    def health(self, session: Session) -> dict:
        current, scores = self.metrics.current, self.group.health()
        parts = self.group.health_parts()
        has_usage = self.snapshot.has_usage
        used = used_parts(has_usage)
        weight = sum(p[2] for p in used)
        bands = {band: [c for c in current if health_band(scores[c.db_id]) == band] for band in ("healthy", "attention", "unhealthy")}
        paid = self.paid_between(session, self.start, self.end)
        attempts = paid["paid"] + paid["failed"]
        weeks = len(current[0].weekly_usage) if current else 0
        # Only people who were customers for the whole time, so new customers don't look like growth.
        settled = [c for c in current if c.signup <= self.today - 7 * weeks]
        return {
            "average": average(current, lambda c: scores[c.db_id]) if current else None,
            "bands": [{"band": band, "customers": len(group), "mrr": total(group, lambda c: c.mrr)} for band, group in bands.items()],
            "parts": [{"key": key, "label": label, "weight": points / weight, "help": help_, "score": float(parts[key].mean()) if current else None} for key, label, points, help_, _ in used],
            "ignored_parts": [] if has_usage else [p[1] for p in PARTS if p[4]],
            "payments": {
                "success_rate": paid["paid"] / attempts if attempts else None, "failed": paid["failed"],
                "past_due": sum(1 for c in current if c.status == "past_due"), "past_due_mrr": total([c for c in current if c.status == "past_due"], lambda c: c.mrr),
            },
            "usage": [
                {"label": day_label(self.today - 7 * (weeks - 1 - i)), "sessions": sum(c.weekly_usage[i] for c in settled) / len(settled)} for i in range(weeks)
            ] if has_usage and settled else [],
            "usage_customers": len(settled),
        }

    # Past scores ------------------------------------------------------------------------------

    def history(self, history: History) -> dict:
        """Scores on earlier dates: the risk, LTV and health trends, and what the risk cards compare with."""
        ids, scores = self.group.id_array(), self.group.health()
        points = []
        for day in history.dates:
            on = history.on(day, ids)
            if len(on):
                points.append(self._history_point(day, on.probability, on.mrr, on.ltv, on.sessions, on.engagement, on.health))
        current = self.metrics.current
        if current:
            column = lambda name: np.array([getattr(c, name) for c in current], dtype=float)
            points.append(self._history_point(self.today, column("churn_probability"), column("mrr"), column("ltv"), column("sessions30d"), column("engagement"), np.array([scores[c.db_id] for c in current])))
        # Weekly scores go back 13 weeks, and 30-day ones a year. Only a date close to the start may stand in for it.
        tolerance = 4 if self.today - self.start <= 91 else 16
        near = min((p for p in points[:-1]), key=lambda p: abs(p["day"] - self.start), default=None)
        base = near if near and abs(near["day"] - self.start) <= tolerance else None
        latest = points[-1] if points else None
        shown = [p for p in points if self.start - tolerance <= p["day"] <= self.end]
        kpis = []
        for id_, key, unit in (("active", "active", "%"), ("high-risk", "high", "%"), ("medium-risk", "medium", "%"), ("low-risk", "low", "%"),
                               ("predicted-churn", "probability", "pts"), ("revenue-at-risk", "revenue_at_risk", "%"), ("ltv", "ltv", "%")):
            then = base[key] if base else None
            change = None
            if base and latest:
                change = latest[key] - then if unit == "pts" else ratio(latest[key], then)
            kpis.append({
                "id": id_, "previous": then, "change": change, "compared_to": base["date_long"] if base else None,
                "trend": [{"date": p["date"], "label": p["label"], "value": p[key]} for p in shown],
            })
        return {"points": shown, "kpis": kpis, "enough": len(shown) > 1}

    def _history_point(self, day: int, probability, mrr, ltv, sessions, engagement, health) -> dict:
        when = date.fromordinal(day)
        return {
            "day": day, "date": when.isoformat(), "date_long": day_label_long(when), "label": day_label(day), "customers": len(probability),
            "active": int((sessions > 0).sum()), "high": int((probability >= HIGH_RISK).sum()),
            "medium": int(((probability >= AT_RISK) & (probability < HIGH_RISK)).sum()), "low": int((probability < AT_RISK).sum()),
            "probability": float(probability.mean()), "revenue_at_risk": float((probability * mrr).sum()), "ltv": float(ltv.mean()),
            "engagement": float(engagement.mean()), "sessions": float(sessions.mean()), "health": float(health.mean()),
            "healthy_share": float((health >= 70).mean()),
        }

    # All together -----------------------------------------------------------------------------

    def overview(self, session: Session) -> dict:
        key = ("overview", self.filters)
        return _saved_view(self.group.base, key, lambda: {
            "meta": self.meta(), "kpis": self.kpis(self.saved_customers(session)), "timeline": self.timeline(session), "risk_bands": self.risk_bands(),
            "segments": self.segments(), "ltv_distribution": self.ltv_distribution(), "cohorts": self.cohorts(), "revenue": self.revenue(session), "health": self.health(session),
        })

    def ltv_distribution(self) -> list[dict]:
        edges = [0, 10_000, 20_000, 30_000, 50_000, 75_000, 100_000, 150_000, None]
        return [{"label": b["label"], "count": b["count"], "min": edges[i], "max": edges[i + 1]} for i, b in enumerate(self.metrics.ltv()["distribution"])]

    def meta(self) -> dict:
        everyone = self.group.base.all
        return {
            "as_of": self.snapshot.as_of.isoformat(), "start": date.fromordinal(self.start + 1).isoformat(), "end": date.fromordinal(self.end).isoformat(),
            "first_day": date.fromordinal(self.group.first_day).isoformat(), "days": self.days, "interval": self.interval,
            "customers": len(self.metrics.current), "all_customers": len(self.group.base.current),
            "churn_source": self.snapshot.churn_source, "ltv_source": self.snapshot.ltv_source, "has_usage": self.snapshot.has_usage, "has_health": self.group.health_known(),
            "industries": sorted({c.industry for c in everyone if c.industry}),
        }


# Lists of customers -------------------------------------------------------------------------------

VIEWS = {
    "current": lambda c, health: True,
    "active": lambda c, health: is_active(c),
    "high-risk": lambda c, health: is_high(c),
    "medium-risk": lambda c, health: is_medium(c),
    "low-risk": lambda c, health: is_low(c),
    "critical-band": lambda c, health: c.risk_band == "critical",
    "high-band": lambda c, health: c.risk_band == "high",
    "at-risk-paying": lambda c, health: is_high(c) and c.mrr > 0,
    "failed-payments": lambda c, health: c.payment_failures90d > 0,
    "falling-usage": lambda c, health: usage_is_falling(c),
    "many-tickets": lambda c, health: c.support_tickets90d >= 3,
    "quiet-high-value": lambda c, health: c.ltv >= HIGH_VALUE and c.last_active_days > 14,
    "healthy": lambda c, health: health_band(health[c.db_id]) == "healthy",
    "attention": lambda c, health: health_band(health[c.db_id]) == "attention",
    "unhealthy": lambda c, health: health_band(health[c.db_id]) == "unhealthy",
}
# These look at a stretch of time, and include customers who have since cancelled.
DATED_VIEWS = ("joined", "left")


def view_members(board: Dashboard, view: str, since: date | None = None, until: date | None = None) -> list[CustomerRecord]:
    if view in DATED_VIEWS:
        first = since.toordinal() if since else board.start + 1
        last = until.toordinal() if until else board.end
        when = (lambda c: c.signup) if view == "joined" else (lambda c: c.cancelled)
        return [c for c in board.metrics.all if first <= when(c) <= last]
    health = board.group.health()
    return [c for c in board.metrics.current if VIEWS[view](c, health)]


def customer_row(c: CustomerRecord, health: dict[int, int], snapshot: Snapshot) -> dict:
    driver = main_driver(c)
    score = health.get(c.db_id)
    last_seen = date.fromordinal(min(c.cancelled, snapshot.today) - c.last_active_days).isoformat() if c.ever_active else None
    return {
        **vars(c), "revenue_at_risk": expected_loss(c), "main_reason": driver["label"] if driver else None, "main_reason_detail": driver.get("detail", "") if driver else "",
        "last_active_date": last_seen, "next_step": next_step(c), "health": score, "health_band": health_band(score) if score is not None else None,
    }


SORTS = {
    "name": lambda c: c.name.lower(), "churnProbability": lambda c: -1 if c.cancelled_date else c.churn_probability, "ltv": lambda c: c.ltv, "mrr": lambda c: c.mrr,
    "revenueAtRisk": expected_loss, "lastActiveDays": lambda c: c.last_active_days,
}


def find_customers(
    board: Dashboard, *, view: str, since: date | None, until: date | None, search: str | None, member_of: str | None,
    min_ltv: float | None, max_ltv: float | None, sort: str, direction: str,
) -> list[CustomerRecord]:
    term = (search or "").strip().lower()
    rule = next((s["test"] for s in SEGMENT_RULES if s["id"] == member_of), None)
    rows = [
        c for c in view_members(board, view, since, until)
        if (not term or term in f"{c.name} {c.company} {c.id}".lower()) and (rule is None or rule(c))
        # The LTV chart leaves out customers who pay nothing.
        and (min_ltv is None or (c.mrr > 0 and c.ltv >= min_ltv)) and (max_ltv is None or (c.mrr > 0 and c.ltv < max_ltv))
    ]
    health = board.group.health()
    key = (lambda c: health.get(c.db_id, -1)) if sort == "health" else SORTS[sort]
    rows.sort(key=lambda c: c.id)
    rows.sort(key=key, reverse=direction == "desc")
    return rows
