from fastapi import APIRouter, Depends

from app.api.deps import get_metrics
from app.schemas.analytics import ChurnData, DashboardData, LtvData, Segment, SimulationPools
from app.schemas.common import DateRange
from app.services.analytics import Metrics

router = APIRouter(tags=["analytics"])


@router.get("/analytics/dashboard", response_model=DashboardData)
def dashboard(range: DateRange = "30d", metrics: Metrics = Depends(get_metrics)):
    return metrics.dashboard(range)


@router.get("/analytics/churn", response_model=ChurnData)
def churn(range: DateRange = "30d", metrics: Metrics = Depends(get_metrics)):
    return metrics.churn(range)


@router.get("/analytics/ltv", response_model=LtvData)
def ltv(metrics: Metrics = Depends(get_metrics)):
    return metrics.ltv()


@router.get("/segments", response_model=list[Segment])
def segments(metrics: Metrics = Depends(get_metrics)):
    return metrics.segments()


@router.get("/simulator/pools", response_model=SimulationPools)
def simulation_pools(metrics: Metrics = Depends(get_metrics)):
    """Customers the Revenue Simulator can target, for each lowest risk level."""
    return {band: metrics.simulation_pool(band) for band in ("medium", "high", "critical")}
