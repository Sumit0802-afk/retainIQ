from fastapi import APIRouter, Depends
from sqlalchemy import exists, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_metrics
from app.core.code_version import restart_needed
from app.models import Customer
from app.services.analytics import Metrics

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check():
    # Start RetainIQ reads restartNeeded, to notice an API that was left open during an update.
    return {"status": "healthy", "application": "RetainIQ", "restartNeeded": restart_needed()}


@router.get("/health/database")
def database_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except OperationalError:
        return {"status": "unreachable"}
    return {"status": "connected"}


@router.get("/meta")
def meta(db: Session = Depends(get_db), metrics: Metrics = Depends(get_metrics)):
    """Where the figures come from. Scores use a rule-based baseline until a model is deployed."""
    snapshot = metrics.snapshot
    return {
        "asOf": snapshot.as_of.isoformat(),
        "customers": len(snapshot.customers),
        "currentCustomers": len(snapshot.current),
        "churnScores": snapshot.churn_source,
        "ltvScores": snapshot.ltv_source,
        "syntheticData": bool(db.scalar(select(exists().where(Customer.organization_id == snapshot.organization_id, Customer.is_synthetic)))),
    }
