"""The figures behind the dashboard, churn, LTV and segment pages.

Each function is a Python copy of the one with the same name in frontend/src/mocks/metrics.ts, so the pages
show the same kinds of numbers in sample mode and with the API.
"""

from bisect import bisect_right
from collections import OrderedDict
from collections.abc import Callable
from itertools import accumulate
from datetime import date
from functools import wraps

from app.services.scoring import band_for, monthly_churn_from
from app.services.simulate import DEFAULT_INPUTS, simulate
from app.services.snapshot import CustomerRecord, Snapshot

PLANS = ["Premium", "Business", "Free"]
BANDS = ["low", "medium", "high", "critical"]
RANGE_DAYS = {"7d": 7, "30d": 30, "90d": 90, "12m": 360}
STEP_DAYS = {"7d": 1, "30d": 3, "90d": 9, "12m": 30}
AT_RISK = 0.15
HIGH_VALUE = 100_000


def total(items, pick: Callable) -> float:
    return sum(pick(item) for item in items)


def average(items, pick: Callable) -> float:
    return total(items, pick) / len(items) if items else 0.0


def by_risk(c: CustomerRecord) -> float:
    return -c.churn_probability


def day_label(day: float) -> str:
    d = date.fromordinal(int(day))
    return f"{d.day} {d.strftime('%b')}"


def month_label(day: float) -> str:
    return date.fromordinal(int(day)).strftime("%b")


class _Index:
    """Sorted signup and cancellation days, so "who was subscribed on day X" takes a lookup, not a scan."""

    def __init__(self, customers: list[CustomerRecord]):
        by_signup = sorted(customers, key=lambda c: c.signup)
        self.cancelled = sorted((c for c in customers if c.cancelled_date), key=lambda c: c.cancelled)
        self.signup_days = [c.signup for c in by_signup]
        self.cancel_days = [c.cancelled for c in self.cancelled]
        self.signup_mrr = [0.0, *accumulate(c.mrr for c in by_signup)]
        self.cancel_mrr = [0.0, *accumulate(c.mrr for c in self.cancelled)]
        self.signup_mrr_days = [0.0, *accumulate(c.mrr * c.signup for c in by_signup)]
        self.cancel_mrr_days = [0.0, *accumulate(c.mrr * c.signup for c in self.cancelled)]

    def _counts(self, day: float) -> tuple[int, int]:
        return bisect_right(self.signup_days, day), bisect_right(self.cancel_days, day)

    def active_count(self, day: float) -> int:
        """Customers who had signed up and not yet cancelled at the end of `day`."""
        joined, left = self._counts(day)
        return joined - left

    def active_mrr(self, day: float) -> float:
        joined, left = self._counts(day)
        return self.signup_mrr[joined] - self.cancel_mrr[left]

    def active_mrr_signup(self, day: float) -> float:
        joined, left = self._counts(day)
        return self.signup_mrr_days[joined] - self.cancel_mrr_days[left]

    def signups_between(self, start: float, end: float) -> int:
        return bisect_right(self.signup_days, end) - bisect_right(self.signup_days, start)

    def cancelled_between(self, start: float, end: float) -> list[CustomerRecord]:
        return self.cancelled[bisect_right(self.cancel_days, start):bisect_right(self.cancel_days, end)]


def remembered(method):
    """Works a figure out once per snapshot. Callers must not change the result."""

    @wraps(method)
    def wrapper(self, *args):
        key = (method.__name__, *args)
        if key not in self._memo:
            self._memo[key] = method(self, *args)
        return self._memo[key]

    return wrapper


class Metrics:
    def __init__(self, snapshot: Snapshot):
        self.snapshot = snapshot
        self.today = snapshot.today
        self.all = snapshot.customers
        self.current = snapshot.current
        self.at_risk = [c for c in self.current if c.churn_probability >= AT_RISK]
        self._memo: dict[tuple, object] = {}
        self._indexes: dict[str | None, _Index] = {}
        # The same customers narrowed down by the dashboard's filters. Goes away together with the snapshot.
        self.views: OrderedDict[tuple, object] = OrderedDict()

    def index(self, plan: str | None = None) -> "_Index":
        if plan not in self._indexes:
            self._indexes[plan] = _Index([c for c in self.all if plan is None or c.plan == plan])
        return self._indexes[plan]

    def cancelled_between(self, start: float, end: float) -> list[CustomerRecord]:
        return self.index().cancelled_between(start, end)

    def churn_rate_between(self, start: float, end: float, plan: str | None = None) -> float:
        """Cancellations as a share of customers at the start, scaled to 30 days."""
        index = self.index(plan)
        opening = index.active_count(start)
        lost = sum(1 for c in index.cancelled_between(start, end) if c.signup <= start)
        return lost / opening * (30 / (end - start)) if opening else 0.0

    @remembered
    def timeline(self, range_: str) -> list[dict]:
        step = STEP_DAYS[range_]
        count = RANGE_DAYS[range_] // step
        points = []
        for i in range(count):
            end = self.today - (count - 1 - i) * step
            start = end - step
            index = self.index()
            points.append({
                "label": month_label(end) if range_ == "12m" else day_label(end),
                "period": day_label(end) if range_ == "7d" else f"{day_label(start + 1)} to {day_label(end)}",
                "customers": index.active_count(end),
                "mrr": index.active_mrr(end),
                "new_customers": index.signups_between(start, end),
                "churned": len(self.cancelled_between(start, end)),
                "churn_rate": self.churn_rate_between(start, end),
            })
        return points

    def average_ltv_at(self, day: float) -> float:
        """Lifetime value as it stood at a past date, keeping today's forward estimate."""
        index = self.index()
        count = index.active_count(day)
        if not count:
            return 0.0
        mrr, mrr_days = index.active_mrr(day), index.active_mrr_signup(day)
        return ((day * mrr - mrr_days) / 30 + mrr * 11) / count

    @remembered
    def simulation_pool(self, minimum_band: str) -> dict:
        included = BANDS[BANDS.index(minimum_band):]
        # Free customers bring in no revenue, so they cannot change the result.
        pool = [c for c in self.current if c.mrr > 0 and c.risk_band in included]
        mrr = total(pool, lambda c: c.mrr)
        return {
            "customers": len(pool),
            "mrr": mrr,
            "monthly_churn": total(pool, lambda c: monthly_churn_from(c.churn_probability) * c.mrr) / mrr if mrr else 0.0,
        }

    @remembered
    def dashboard(self, range_: str) -> dict:
        days = RANGE_DAYS[range_]
        start = self.today - days
        before = start - days
        index = self.index()
        now, then = index.active_count(self.today), index.active_count(start)
        mrr_now, mrr_then = index.active_mrr(self.today), index.active_mrr(start)
        churn_now, churn_then = self.churn_rate_between(start, self.today), self.churn_rate_between(before, start)
        step = (self.today - start) / 11
        points = [start + i * step for i in range(12)]
        ratio = lambda a, b: a / b - 1 if b else 0.0
        kpis = [
            {"id": "customers", "label": "Total customers", "value": now, "format": "number", "change": ratio(now, then),
             "change_unit": "%", "higher_is_better": True, "trend": [index.active_count(t) for t in points]},
            {"id": "churn", "label": "Monthly leaving rate", "value": churn_now, "format": "percent", "change": churn_now - churn_then,
             "change_unit": "pts", "higher_is_better": False, "trend": [self.churn_rate_between(t - 30, t) for t in points]},
            {"id": "revenue", "label": "Monthly revenue", "value": mrr_now, "format": "currency", "change": ratio(mrr_now, mrr_then),
             "change_unit": "%", "higher_is_better": True, "trend": [index.active_mrr(t) for t in points]},
            {"id": "ltv", "label": "Average LTV", "value": average(self.current, lambda c: c.ltv), "format": "currency",
             "change": ratio(self.average_ltv_at(self.today), self.average_ltv_at(start)), "change_unit": "%", "higher_is_better": True,
             "trend": [self.average_ltv_at(t) for t in points]},
        ]
        return {
            "kpis": kpis,
            "growth": self.timeline(range_),
            "plans": [self._plan_share(plan) for plan in PLANS],
            "at_risk": sorted(self.at_risk, key=by_risk)[:5],
            "revenue_impact": {
                "at_risk_customers": len(self.at_risk),
                "at_risk_mrr": total(self.at_risk, lambda c: c.mrr),
                "result": simulate(self.simulation_pool(DEFAULT_INPUTS["minimum_band"])),
            },
        }

    def _plan_share(self, plan: str) -> dict:
        group = [c for c in self.current if c.plan == plan]
        return {"plan": plan, "customers": len(group), "mrr": total(group, lambda c: c.mrr), "share": len(group) / len(self.current) if self.current else 0.0}

    @remembered
    def churn(self, range_: str) -> dict:
        start = self.today - RANGE_DAYS[range_]
        lost = self.cancelled_between(start, self.today)
        # Steps of 5 points line up with the edges of the risk bands.
        distribution = [
            {"label": f"{i * 5}%", "period": f"{i * 5} to {i * 5 + 5}% risk", "band": band_for((i * 5 + 1) / 100),
             "count": sum(1 for c in self.current if min(19, int(c.churn_probability * 20 + 1e-9)) == i)}
            for i in range(20)
        ]
        labels = list(dict.fromkeys(d["label"] for c in self.at_risk for d in c.risk_drivers if d["label"] != "Base rate"))
        points = lambda c, label: next((d["points"] for d in c.risk_drivers if d["label"] == label), 0)
        drivers = [
            {"label": label, "customers": sum(1 for c in self.at_risk if any(d["label"] == label for d in c.risk_drivers)),
             "average_points": average(self.at_risk, lambda c: points(c, label))}
            for label in labels
        ]
        bands = []
        for band in BANDS:
            group = [c for c in self.current if c.risk_band == band]
            bands.append({"band": band, "customers": len(group), "mrr": total(group, lambda c: c.mrr), "average_probability": average(group, lambda c: c.churn_probability)})
        return {
            "churn_rate": self.churn_rate_between(start, self.today),
            "previous_churn_rate": self.churn_rate_between(start - RANGE_DAYS[range_], start),
            "churned": len(lost),
            "mrr_lost": total(lost, lambda c: c.mrr),
            "at_risk_customers": len(self.at_risk),
            "at_risk_mrr": total(self.at_risk, lambda c: c.mrr),
            "trend": self.timeline(range_),
            "distribution": distribution,
            "bands": bands,
            "drivers": sorted(drivers, key=lambda d: -d["average_points"]),
            "by_plan": [
                {"plan": plan, "churn_rate": self.churn_rate_between(start, self.today, plan), "churned": sum(1 for c in lost if c.plan == plan)}
                for plan in PLANS
            ],
            "high_risk": sorted(self.at_risk, key=by_risk),
        }

    @remembered
    def ltv(self) -> dict:
        paying = [c for c in self.current if c.mrr > 0]
        edges = [0, 10_000, 20_000, 30_000, 50_000, 75_000, 100_000, 150_000, float("inf")]
        names = ["Under ₹10K", "₹10K to 20K", "₹20K to 30K", "₹30K to 50K", "₹50K to 75K", "₹75K to 1L", "₹1L to 1.5L", "Over ₹1.5L"]
        ranked = sorted(paying, key=lambda c: -c.ltv)
        grand = total(ranked, lambda c: c.ltv)
        cuts = [0, round(len(ranked) * 0.1), round(len(ranked) * 0.4), len(ranked)]
        tier_names = [("Top tier", "Highest 10% by LTV"), ("Core", "Next 30%"), ("Developing", "Remaining 60%")]
        tiers = []
        for i, (label, description) in enumerate(tier_names):
            group = ranked[cuts[i]:cuts[i + 1]]
            value = total(group, lambda c: c.ltv)
            tiers.append({"label": label, "description": description, "customers": len(group), "ltv": value, "share": value / grand if grand else 0.0})
        by_plan = []
        for plan in PLANS:
            group = [c for c in self.current if c.plan == plan]
            by_plan.append({"plan": plan, "customers": len(group), "to_date": total(group, lambda c: c.revenue_to_date),
                            "predicted": total(group, lambda c: c.predicted_ltv), "mrr": total(group, lambda c: c.mrr)})
        return {
            "average_ltv": average(self.current, lambda c: c.ltv),
            "average_predicted": average(self.current, lambda c: c.predicted_ltv),
            "average_to_date": average(self.current, lambda c: c.revenue_to_date),
            "total_predicted": total(self.current, lambda c: c.predicted_ltv),
            "distribution": [{"label": label, "count": sum(1 for c in paying if edges[i] <= c.ltv < edges[i + 1])} for i, label in enumerate(names)],
            "by_plan": by_plan,
            "tiers": tiers,
            "top": ranked[:50],
        }

    @remembered
    def segment_members(self, segment_id: str) -> list[CustomerRecord]:
        rule = next((s for s in SEGMENT_RULES if s["id"] == segment_id), None)
        return [c for c in self.current if rule["test"](c)] if rule else []

    @remembered
    def segments(self) -> list[dict]:
        result = []
        for rule in SEGMENT_RULES:
            members = self.segment_members(rule["id"])
            share = lambda plan: sum(1 for c in members if c.plan == plan) / (len(members) or 1)
            result.append({
                "id": rule["id"], "name": rule["name"], "group": rule["group"], "rule": rule["rule"],
                "customers": len(members),
                "share": len(members) / len(self.current) if self.current else 0.0,
                "mrr": total(members, lambda c: c.mrr),
                "average_ltv": average(members, lambda c: c.ltv),
                "average_engagement": average(members, lambda c: c.engagement),
                "average_risk": average(members, lambda c: c.churn_probability),
                "plan_mix": {plan: share(plan) for plan in PLANS},
                "top": sorted(members, key=lambda c: (-c.ltv, -c.churn_probability))[:5],
            })
        return result


SEGMENT_RULES = [
    {"id": "premium", "name": "Premium", "group": "Plan", "rule": "On the Premium plan", "test": lambda c: c.plan == "Premium"},
    {"id": "business", "name": "Business", "group": "Plan", "rule": "On the Business plan", "test": lambda c: c.plan == "Business"},
    {"id": "free", "name": "Free", "group": "Plan", "rule": "On the Free plan", "test": lambda c: c.plan == "Free"},
    {"id": "high-value", "name": "High value", "group": "Value and risk", "rule": "LTV of ₹1L or more", "test": lambda c: c.ltv >= HIGH_VALUE},
    {"id": "at-risk", "name": "At risk", "group": "Value and risk", "rule": "Leaving risk of 15% or more", "test": lambda c: c.churn_probability >= AT_RISK},
    {"id": "power-users", "name": "Power users", "group": "Engagement", "rule": "Engagement score 70 or more", "test": lambda c: c.engagement >= 70},
    {"id": "steady", "name": "Steady", "group": "Engagement", "rule": "Engagement score 45 to 69", "test": lambda c: 45 <= c.engagement < 70},
    {"id": "drifting", "name": "Drifting", "group": "Engagement", "rule": "Engagement score 25 to 44", "test": lambda c: 25 <= c.engagement < 45},
    {"id": "dormant", "name": "Dormant", "group": "Engagement", "rule": "Engagement score under 25", "test": lambda c: c.engagement < 25},
]
