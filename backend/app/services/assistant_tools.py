"""The questions Gemini may ask our data. Each tool only reads, and returns figures already worked out and formatted.

Gemini never sees the database. It picks a tool by its description, this file runs it, and Gemini words the answer.
Emails are left out on purpose, because everything returned here is sent to Google.
"""

from app.services import audit
from app.services.ai_safety import check_arguments, clean_data
from app.services.analytics import AT_RISK, BANDS, PLANS, RANGE_DAYS, SEGMENT_RULES, Metrics, total
from app.services.customers import search_customers
from app.services.formatting import RANGE_LABELS, RISK_LABELS, format_currency, format_date, format_number, format_percent
from app.services.snapshot import CustomerRecord

MAX_ROWS = 10
# For one question. More than this is a model going round in circles, or being led astray.
MAX_CALLS = 15
_SORTS = {
    "leaving_risk": "churnProbability", "ltv": "ltv", "monthly_revenue": "mrr", "engagement": "engagement",
    "signup_date": "signupDate", "name": "name",
}


def _choice(description: str, values) -> dict:
    return {"type": "string", "description": description, "enum": list(values)}


_RANGE = _choice("Period to look at. Defaults to 30d.", RANGE_DAYS)

DECLARATIONS = [
    {
        "name": "get_overview",
        "description": "Headline figures: customers, monthly leaving rate, monthly revenue, average LTV, how each changed, and customers per plan.",
        "parameters": {"type": "object", "properties": {"range": _RANGE}},
    },
    {
        "name": "find_customers",
        "description": "Lists customers that match filters, in a chosen order. Use it for 'who should I call', 'top customers' or to find someone by name. "
                       "Sort by revenue_at_risk (leaving risk x monthly revenue) to choose who to contact first.",
        "parameters": {"type": "object", "properties": {
            "search": {"type": "string", "description": "Part of a customer's name, company or code"},
            "plan": _choice("Only this plan", PLANS),
            "risk": _choice("Only this risk band", BANDS),
            "segment": _choice("Only this segment", [s["id"] for s in SEGMENT_RULES]),
            "status": _choice("Current customers (the default), cancelled ones, or all", ["current", "cancelled", "all"]),
            "sort": _choice("Defaults to leaving_risk", [*_SORTS, "revenue_at_risk"]),
            "direction": _choice("Defaults to desc, highest first", ["asc", "desc"]),
            "limit": {"type": "integer", "description": f"How many to list, 1 to {MAX_ROWS}. Defaults to 5."},
        }},
    },
    {
        "name": "get_customer",
        "description": "Everything about one customer: plan, payments, usage, leaving risk and the factors behind it. Needs the code from find_customers.",
        "parameters": {"type": "object", "properties": {"customer_id": {"type": "string", "description": "Such as CUST0000001"}}, "required": ["customer_id"]},
    },
    {
        "name": "get_leaving_risk",
        "description": "Why customers leave: cancellations in a period, customers at risk, the main risk factors, and figures per risk band and plan.",
        "parameters": {"type": "object", "properties": {"range": _RANGE}},
    },
    {
        "name": "get_ltv",
        "description": "Lifetime value: averages, the 12-month forecast, value tiers and figures per plan.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "get_segments",
        "description": "The 9 customer segments with their size, revenue, average risk, LTV and engagement.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "get_campaigns",
        "description": "Retention campaigns with their status and measured results.",
        "parameters": {"type": "object", "properties": {}},
    },
]

_DECLARED = {d["name"]: d for d in DECLARATIONS}


class ToolBox:
    """Runs the tools for one question, and keeps the table and links to show under the answer.

    The table is built here, not by Gemini, so its figures are always the ones in the database.
    """

    def __init__(self, metrics: Metrics, campaigns: list[dict]):
        self.metrics = metrics
        self.campaigns = campaigns
        self.reset()

    def reset(self) -> None:
        """Forgets the last attempt, before the question is asked again."""
        self.table: dict | None = None
        self.links: list[dict] = []
        self.calls: list[tuple[str, dict]] = []
        # What Gemini was told, so its answer can be checked against it.
        self.results: list[dict] = []

    def run(self, name: str, args: dict) -> dict:
        result = clean_data(self._run(name, args))
        self.calls.append((name, args))
        self.results.append(result)
        return result

    def _run(self, name: str, args: dict) -> dict:
        tools = {
            "get_overview": self.get_overview, "find_customers": self.find_customers, "get_customer": self.get_customer,
            "get_leaving_risk": self.get_leaving_risk, "get_ltv": self.get_ltv, "get_segments": self.get_segments,
            "get_campaigns": self.get_campaigns,
        }
        # Only this list can ever run. Everything on it reads the figures of the signed-in person's company, and changes nothing.
        if name not in tools or name not in _DECLARED:
            audit.notice("ai.tool_refused", company_id=self.metrics.snapshot.organization_id)
            return {"error": "There is no tool with that name."}
        if len(self.calls) >= MAX_CALLS:
            return {"error": "No more tools can be used for this question. Answer with what you have."}
        try:
            check_arguments(_DECLARED[name], args)
            return tools[name](**args)
        except (TypeError, ValueError, KeyError) as error:
            # Gemini reads this and can call the tool again with better arguments.
            return {"error": f"Those arguments don't work: {error}"}

    def _link(self, label: str, href: str) -> None:
        if all(link["href"] != href for link in self.links):
            self.links.append({"label": label, "href": href})

    def get_overview(self, range: str = "30d") -> dict:
        data = self.metrics.dashboard(range)
        shown = {"number": format_number, "percent": format_percent, "currency": format_currency}
        self._link("Open dashboard", "/dashboard")
        return {
            "as_of": format_date(self.metrics.snapshot.as_of.isoformat()),
            "period": RANGE_LABELS[range],
            "figures": [
                {"name": k["label"], "value": shown[k["format"]](k["value"]),
                 "change": f"{k['change'] * 100:+.1f} points" if k["change_unit"] == "pts" else f"{k['change'] * 100:+.1f}%"}
                for k in data["kpis"]
            ],
            "at_risk_customers": format_number(len(self.metrics.at_risk)),
            "at_risk_monthly_revenue": format_currency(total(self.metrics.at_risk, lambda c: c.mrr)),
            "plans": [{"plan": p["plan"], "customers": format_number(p["customers"]), "monthly_revenue": format_currency(p["mrr"])} for p in data["plans"]],
        }

    def find_customers(
        self, search: str | None = None, plan: str | None = None, risk: str | None = None, segment: str | None = None,
        status: str = "current", sort: str = "leaving_risk", direction: str = "desc", limit: int = 5,
    ) -> dict:
        if segment and segment not in {s["id"] for s in SEGMENT_RULES}:
            raise ValueError(f"unknown segment {segment}")
        if sort != "revenue_at_risk" and sort not in _SORTS:
            raise ValueError(f"unknown sort {sort}")
        rows = search_customers(
            self.metrics, search=search, plan=plan, status=None, risk=risk, segment=segment, page=1, page_size=max(1, len(self.metrics.all)),
            sort=_SORTS.get(sort, "churnProbability"), direction=direction,
        )["rows"]
        if status != "all":
            rows = [c for c in rows if bool(c.cancelled_date) == (status == "cancelled")]
        if sort == "revenue_at_risk":
            rows = sorted(rows, key=_revenue_at_risk, reverse=direction == "desc")
        shown = rows[:min(MAX_ROWS, max(1, int(limit)))]
        if len(shown) == 1:
            self._link(f"Open {shown[0].name}", f"/customers/{shown[0].id}")
        elif shown:
            self.table = {
                "columns": ["Customer", "Company", "Risk", "Monthly", "LTV"],
                "rows": [[c.name, c.company, _risk(c), format_currency(c.mrr), format_currency(c.ltv)] for c in shown],
            }
            self._link("View customers", f"/customers?segment={segment}" if segment else "/customers")
        return {"matching": format_number(len(rows)), "monthly_revenue_of_all_matching": format_currency(total(rows, lambda c: c.mrr)), "listed": [_brief(c) for c in shown]}

    def get_customer(self, customer_id: str) -> dict:
        c = self.metrics.snapshot.find(customer_id.strip().upper())
        if c is None:
            return {"error": f"No customer has the code {customer_id}."}
        self._link(f"Open {c.name}", f"/customers/{c.id}")
        return {
            **_brief(c), "city": c.city, "billing": c.billing_cycle, "seats": c.seats, "customer_since": format_date(c.signup_date),
            "paid_so_far": format_currency(c.revenue_to_date), "expected_next_12_months": format_currency(c.predicted_ltv),
            "support_tickets_90_days": c.support_tickets90d, "sessions_per_week_oldest_first": c.weekly_usage,
            "risk_factors": [{"factor": d["label"], "detail": d.get("detail", ""), "adds_to_risk": f"{d['points'] * 100:.0f} points"} for d in c.risk_drivers],
        }

    def get_leaving_risk(self, range: str = "30d") -> dict:
        data = self.metrics.churn(range)
        self._link("Open leaving risk", "/churn")
        return {
            "period": RANGE_LABELS[range],
            "customers_who_left": format_number(data["churned"]), "monthly_revenue_lost": format_currency(data["mrr_lost"]),
            "monthly_leaving_rate": format_percent(data["churn_rate"]), "previous_period_rate": format_percent(data["previous_churn_rate"]),
            "at_risk_means": f"leaving risk of {format_percent(AT_RISK, 0)} or more in the next 30 days",
            "at_risk_customers": format_number(data["at_risk_customers"]), "at_risk_monthly_revenue": format_currency(data["at_risk_mrr"]),
            "factors_among_at_risk": [
                {"factor": d["label"], "customers": format_number(d["customers"]), "average_added": f"{d['average_points'] * 100:.1f} points"} for d in data["drivers"]
            ],
            "bands": [{"band": RISK_LABELS[b["band"]], "customers": format_number(b["customers"]), "monthly_revenue": format_currency(b["mrr"])} for b in data["bands"]],
            "plans": [{"plan": p["plan"], "left": format_number(p["churned"]), "monthly_rate": format_percent(p["churn_rate"])} for p in data["by_plan"]],
        }

    def get_ltv(self) -> dict:
        data = self.metrics.ltv()
        self._link("Open LTV analytics", "/ltv")
        return {
            "average_ltv": format_currency(data["average_ltv"]), "average_paid_so_far": format_currency(data["average_to_date"]),
            "average_expected_next_12_months": format_currency(data["average_predicted"]),
            "total_expected_next_12_months": format_currency(data["total_predicted"]),
            "tiers": [{"tier": t["label"], "who": t["description"], "customers": format_number(t["customers"]), "share_of_ltv": format_percent(t["share"], 0)} for t in data["tiers"]],
            "plans": [{"plan": p["plan"], "customers": format_number(p["customers"]), "expected_next_12_months": format_currency(p["predicted"])} for p in data["by_plan"]],
        }

    def get_segments(self) -> dict:
        self._link("Open segmentation", "/segments")
        return {"segments": [
            {"id": s["id"], "name": s["name"], "rule": s["rule"], "customers": format_number(s["customers"]), "monthly_revenue": format_currency(s["mrr"]),
             "average_risk": format_percent(s["average_risk"]), "average_ltv": format_currency(s["average_ltv"]), "average_engagement": round(s["average_engagement"])}
            for s in self.metrics.segments()
        ]}

    def get_campaigns(self) -> dict:
        self._link("View campaigns", "/campaigns")
        listed = []
        for c in self.campaigns[:20]:
            results = c["results"]
            listed.append({
                "name": c["name"], "segment": c["segment"], "status": c["status"],
                "results": {
                    "contacted": format_number(results["contacted"]), "retained_because_of_campaign": format_number(results["retained"]),
                    "retention_contacted": format_percent(results["treated_retention"]),
                    "retention_holdout": format_percent(results["holdout_retention"]) if c["holdout_percent"] else "no holdout group",
                } if results else "not measured yet",
            })
        return {"campaigns": listed}


def _revenue_at_risk(c: CustomerRecord) -> float:
    return 0.0 if c.cancelled_date else c.churn_probability * c.mrr


def _risk(c: CustomerRecord) -> str:
    return "Cancelled" if c.cancelled_date else format_percent(c.churn_probability, 0)


def _brief(c: CustomerRecord) -> dict:
    main = next((d["label"] for d in c.risk_drivers if d["label"] != "Base rate"), None)
    return {
        "customer_id": c.id, "name": c.name, "company": c.company, "plan": c.plan,
        "status": f"cancelled on {format_date(c.cancelled_date)}" if c.cancelled_date else "current",
        "leaving_risk": _risk(c), "main_risk_factor": main, "monthly_revenue": format_currency(c.mrr), "ltv": format_currency(c.ltv),
        "engagement_score": c.engagement, "days_since_last_active": c.last_active_days, "failed_payments_90_days": c.payment_failures90d,
    }
