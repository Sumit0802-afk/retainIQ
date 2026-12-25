"""Trains a company's models in the background, and remembers how it went until the API restarts."""

import logging
import threading
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Organization
from app.services.snapshot import forget_snapshot


@dataclass
class Training:
    # "idle", "running", "done" or "failed".
    status: str = "idle"
    # One entry per model, once done.
    results: list[dict] = field(default_factory=list)
    # What went wrong, once failed. Left out online, where the reader can't do anything with it.
    error: str | None = None


_trainings: dict[int, Training] = {}
_lock = threading.Lock()

NAMES = {"churn": "Leaving risk", "ltv": "LTV"}
METRICS = {"pr_auc": "PR-AUC", "r2": "R²"}


def state(organization_id: int) -> Training:
    with _lock:
        return _trainings.get(organization_id) or Training()


def is_running(organization_id: int) -> bool:
    return state(organization_id).status == "running"


def _explain(model_type: str, outcome: dict) -> dict:
    if "skipped" in outcome:
        status, message = "skipped", f"{outcome['skipped']} The simple formula is used instead."
    else:
        metric = METRICS[outcome["metric"]]
        grades = f"{metric} {outcome['score']:.2f} against {outcome['baseline']:.2f}"
        if outcome["deployed"]:
            status, message = "deployed", f"The new model beat the simple baseline ({grades}) and now scores {outcome['predictions']:,} customers."
        else:
            status, message = "not_better", f"The new model didn't beat the simple baseline ({grades}), so your scores stay as they were."
    return {"id": model_type, "name": NAMES[model_type], "status": status, "message": message}


def train(session: Session, organization_id: int) -> list[dict]:
    # Imported here because the training packages take a moment to load.
    from app.ml.training import train_all

    # An import has to wait until the training is finished.
    session.execute(select(Organization.id).where(Organization.id == organization_id).with_for_update(key_share=True))
    return [_explain(model_type, outcome) for model_type, outcome in train_all(session, organization_id).items()]


def _reason(error: Exception) -> str:
    first_line = next(iter(str(error).strip().splitlines()), "")
    return f"{type(error).__name__}: {first_line}"[:300]


def _run(organization_id: int) -> None:
    from app.db.session import SessionLocal
    from app.db.tenancy import company

    try:
        with SessionLocal() as session, company(session, organization_id), session.begin():
            results = train(session, organization_id)
        finished = Training("done", results)
    except Exception as error:
        logging.getLogger("uvicorn.error").exception("Training failed")
        finished = Training("failed", error=None if settings.app_env == "production" else _reason(error))
    forget_snapshot(organization_id)
    with _lock:
        _trainings[organization_id] = finished


def start(organization_id: int) -> bool:
    """False when a training is already running."""
    with _lock:
        current = _trainings.get(organization_id)
        if current and current.status == "running":
            return False
        _trainings[organization_id] = Training("running")
    threading.Thread(target=_run, args=(organization_id,), daemon=True).start()
    return True


def forget(organization_id: int) -> None:
    with _lock:
        _trainings.pop(organization_id, None)
