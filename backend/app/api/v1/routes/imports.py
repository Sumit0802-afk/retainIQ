import json
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_admin, get_db, get_editor, get_organization, limited
from app.core.code_version import RESTART_MESSAGE, restart_needed
from app.core.security import training_limiter
from app.models import Organization, User
from app.schemas.imports import ImportKind, ImportOverview, ImportPreview, ImportResult, TrainingState
from app.services import imports as service
from app.services import training
from app.services.audit import record as log
from app.services.csv_files import MAX_BYTES, FileError, check_name
from app.services.snapshot import forget_snapshot

router = APIRouter(tags=["imports"])


class Upload:
    """The file and the choices made on the import page. The file is sent for the check and again to save it, so nothing is kept in between."""

    def __init__(
        self,
        file: UploadFile = File(),
        # {"customer_id": "Client No", ...}. Left out, the columns are matched by name.
        mapping: str | None = Form(None, max_length=20_000),
        # {"Gold": "Premium", ...}
        plans: str = Form("{}", max_length=50_000),
        date_order: Literal["auto", "day", "month"] = Form("auto"),
    ):
        self.name = file.filename or "file.csv"
        try:
            check_name(self.name)
        except FileError as error:
            raise HTTPException(400, str(error)) from error
        self.data = file.file.read(MAX_BYTES + 1)
        self.mapping = self._names(mapping) if mapping is not None else None
        self.plans = self._names(plans)
        self.date_order = date_order

    @staticmethod
    def _names(value: str) -> dict:
        try:
            names = json.loads(value)
        except ValueError:
            names = None
        if not isinstance(names, dict) or not all(isinstance(v, str | None) for v in names.values()):
            raise HTTPException(400, "The column choices can't be read. Reload the page and try again.")
        return names


def get_own_company(organization: Organization = Depends(get_organization)) -> Organization:
    if service.is_demo(organization):
        raise HTTPException(409, "This is the demo workspace, which holds invented customers. Create your own account to add real data.")
    if training.is_running(organization.id):
        raise HTTPException(409, "The model is being trained right now. Try again when it is done.")
    return organization


@router.get("/imports", response_model=ImportOverview)
def get_overview(db: Session = Depends(get_db), organization: Organization = Depends(get_organization)):
    """What the company has added so far, and where its scores come from."""
    return {**service.overview(db, organization), "training": training.state(organization.id)}


@router.post("/imports/{kind}/preview", response_model=ImportPreview)
def preview_file(
    kind: ImportKind, upload: Upload = Depends(), db: Session = Depends(get_db),
    organization: Organization = Depends(get_own_company), _: User = Depends(get_editor),
):
    """Checks a file without saving anything."""
    try:
        return service.preview(db, organization.id, kind, upload.data, upload.mapping, upload.plans, upload.date_order)
    except FileError as error:
        raise HTTPException(400, str(error)) from error


@router.post("/imports/{kind}", response_model=ImportResult)
def import_file(
    kind: ImportKind, upload: Upload = Depends(), db: Session = Depends(get_db),
    organization: Organization = Depends(get_own_company), user: User = Depends(get_editor),
):
    """Saves the good rows into the signed-in user's own company."""
    try:
        result = service.save_file(db, organization, user, kind, upload.name, upload.data, upload.mapping, upload.plans, upload.date_order)
    except FileError as error:
        raise HTTPException(400, str(error)) from error
    db.commit()
    forget_snapshot(organization.id)
    return result


@router.delete("/imports", status_code=204)
def delete_data(db: Session = Depends(get_db), organization: Organization = Depends(get_own_company), user: User = Depends(get_admin)):
    """Deletes the company's customers, history, scores and campaigns. Accounts and settings stay."""
    model_files = service.delete_everything(db, organization, user)
    db.commit()
    forget_snapshot(organization.id)
    training.forget(organization.id)
    for path in model_files:
        # The names come from the database. Nothing outside the models' folder may ever be deleted.
        if path.resolve().is_relative_to(service.MODELS):
            path.unlink(missing_ok=True)
    return Response(status_code=204)


@router.post("/models/train", response_model=TrainingState, status_code=202, dependencies=[Depends(limited(training_limiter, "Training ran 10 times in the last hour. Try again later.", per_company=True))])
def train_models(db: Session = Depends(get_db), organization: Organization = Depends(get_organization), user: User = Depends(get_editor)):
    """Starts training in the background. `GET /imports` says when it is done."""
    if restart_needed():
        raise HTTPException(409, RESTART_MESSAGE)
    if not training.start(organization.id):
        raise HTTPException(409, "The model is already being trained.")
    log(db, organization.id, user, "models.training_started", "model")
    db.commit()
    return training.state(organization.id)
