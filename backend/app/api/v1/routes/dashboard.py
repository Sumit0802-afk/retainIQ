from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_editor, get_metrics, get_user, limited
from app.api.v1.routes.insights import AI_LIMITS
from app.core.security import export_limiter
from app.models import DashboardLayout, User
from app.schemas.common import Plan, SegmentId
from app.schemas.customer import Paginated
from app.schemas.dashboard import DashboardCustomer, DashboardHistory, DashboardOverview, InsightReport, Interval, LayoutOut, LayoutUpdate, Preset, ViewName
from app.services.analytics import Metrics
from app.services.audit import record as log
from app.services.dashboard import DATED_VIEWS, VIEWS, Dashboard, Filters, customer_row, find_customers
from app.services.history import get_history
from app.services.insights import generate_insights, read_insights

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

SortKey = Literal["name", "churnProbability", "ltv", "mrr", "revenueAtRisk", "lastActiveDays", "health"]
# More rows than this don't fit in a browser download or a spreadsheet anyone reads.
MAX_EXPORT = 20_000


def get_filters(
    range: Preset = "90d", start: Annotated[date | None, Query(alias="from")] = None, end: Annotated[date | None, Query(alias="to")] = None, interval: Interval = "auto",
    plan: Plan | None = None, segment: SegmentId | None = None, risk: Literal["high", "medium", "low"] | None = None,
    industry: str | None = Query(None, max_length=80), min_revenue: float | None = Query(None, ge=0, le=1e9), max_revenue: float | None = Query(None, gt=0, le=1e9),
) -> Filters:
    if range != "custom":
        start = end = None
    elif start is None or end is None:
        raise HTTPException(422, "Choose both a first and a last day.")
    elif start > end:
        raise HTTPException(422, "The first day must not be after the last day.")
    return Filters(range, start, end, interval, plan, segment, risk, industry or None, min_revenue, max_revenue)


def get_dashboard(filters: Filters = Depends(get_filters), metrics: Metrics = Depends(get_metrics)) -> Dashboard:
    """The company comes from the signed-in user, through get_metrics. No filter can reach another company."""
    if filters.range == "custom" and filters.start and filters.start.toordinal() > metrics.today:
        raise HTTPException(422, "The first day is after your newest data.")
    return Dashboard(metrics, filters)


@router.get("/overview", response_model=DashboardOverview)
def overview(board: Dashboard = Depends(get_dashboard), db: Session = Depends(get_db)):
    return board.overview(db)


@router.get("/history", response_model=DashboardHistory)
def history(board: Dashboard = Depends(get_dashboard), db: Session = Depends(get_db)):
    """Scores on earlier dates. Separate, because the first request after new data has to work them out."""
    return board.history(get_history(db, board.group.base.snapshot))


class CustomerQuery:
    def __init__(
        self, view: str = Query("current", description=f"One of: {', '.join([*VIEWS, *DATED_VIEWS])}"), since: date | None = None, until: date | None = None,
        search: str | None = Query(None, max_length=100), member_of: SegmentId | None = None, min_ltv: float | None = None, max_ltv: float | None = None,
        sort: SortKey = "churnProbability", direction: Literal["asc", "desc"] = "desc",
    ):
        if view not in VIEWS and view not in DATED_VIEWS:
            raise HTTPException(422, "Unknown view.")
        self.values = dict(view=view, since=since, until=until, search=search, member_of=member_of, min_ltv=min_ltv, max_ltv=max_ltv, sort=sort, direction=direction)


def _known_health(board: Dashboard) -> dict[int, int]:
    return board.group.health() if board.group.health_known() else {}


@router.get("/customers", response_model=Paginated[DashboardCustomer])
def customers(query: CustomerQuery = Depends(), page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100), board: Dashboard = Depends(get_dashboard)):
    rows = find_customers(board, **query.values)
    # A page past the end shows the last page.
    page = min(page, max(1, -(-len(rows) // page_size)))
    health, first = _known_health(board), (page - 1) * page_size
    return {"rows": [customer_row(c, health, board.snapshot) for c in rows[first:first + page_size]], "total": len(rows), "page": page, "page_size": page_size}


@router.get("/customers/export", response_model=list[DashboardCustomer], dependencies=[Depends(limited(export_limiter, "Too many downloads. Try again later."))])
def export_customers(query: CustomerQuery = Depends(), board: Dashboard = Depends(get_dashboard), db: Session = Depends(get_db), user: User = Depends(get_user)):
    """Every row of the list, for a download."""
    health = _known_health(board)
    rows = [customer_row(c, health, board.snapshot) for c in find_customers(board, **query.values)[:MAX_EXPORT]]
    log(db, user.organization_id, user, "data.exported", "customers", None, {"view": query.values["view"], "rows": len(rows)})
    db.commit()
    return rows


@router.get("/insights", response_model=InsightReport)
def insights(board: Dashboard = Depends(get_dashboard), db: Session = Depends(get_db)):
    """The saved AI insights for these filters, or rule-based ones. Never calls Gemini."""
    return read_insights(db, board)


@router.post("/insights", response_model=InsightReport, dependencies=AI_LIMITS)
def new_insights(board: Dashboard = Depends(get_dashboard), db: Session = Depends(get_db), user: User = Depends(get_editor)):
    return generate_insights(db, board, user)


def _layout(db: Session, user: User) -> DashboardLayout | None:
    return db.scalar(select(DashboardLayout).where(DashboardLayout.user_id == user.id, DashboardLayout.organization_id == user.organization_id))


def _save_layout(db: Session, user: User, view: str, change) -> dict:
    saved = _layout(db, user)
    layouts = change(dict(saved.layouts) if saved else {})
    values = {"active_view": view, "layouts": layouts}
    # An upsert, because two tabs may save at the same moment.
    db.execute(insert(DashboardLayout).values(user_id=user.id, organization_id=user.organization_id, **values).on_conflict_do_update(constraint="uq_dashboard_layouts_user_id_organization_id", set_=values))
    db.commit()
    return values


@router.get("/layout", response_model=LayoutOut)
def get_layout(db: Session = Depends(get_db), user: User = Depends(get_user)):
    saved = _layout(db, user)
    return {"active_view": saved.active_view if saved else None, "layouts": saved.layouts if saved else {}}


@router.patch("/layout", response_model=LayoutOut)
def save_layout(data: LayoutUpdate, db: Session = Depends(get_db), user: User = Depends(get_user)):
    """Saves this person's own arrangement. Viewers may too, because it changes nothing for anyone else."""
    widgets = None if data.widgets is None else [w.model_dump() for w in {w.id: w for w in data.widgets}.values()]
    return _save_layout(db, user, data.view, lambda layouts: layouts if widgets is None else {**layouts, data.view: widgets})


@router.delete("/layout/{view}", status_code=204)
def reset_layout(view: ViewName, db: Session = Depends(get_db), user: User = Depends(get_user)):
    _save_layout(db, user, view, lambda layouts: {k: v for k, v in layouts.items() if k != view})
    return Response(status_code=204)
