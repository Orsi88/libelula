import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select

from app.audit.service import record_user_action
from app.auth.deps import DB, CurrentUser
from app.images.models import Image
from app.ml_models.models import Analysis, ModelVersion
from app.occurrences.models import Occurrence, OccurrenceReview
from app.occurrences.service import status_after_review
from app.projects.access import CLOSED, can_review, project_for
from app.users.models import AppUser

router = APIRouter(tags=["occurrences"])

Status = Literal["AWAITING_REVIEW", "CONFIRMED", "DISCARDED", "REVIEWED_CONFIRMED", "REVIEWED_DISCARDED"]


class OccurrenceItem(BaseModel):
    id: str
    image_id: str
    status: str
    created_at: datetime
    captured_at: datetime | None  # null = "Not tracked"
    original_filename: str | None
    confidence: Decimal | None  # of the analysis that opened it
    reviews: int


class AnalysisOut(BaseModel):
    id: str
    model: str
    status: str
    requested_at: datetime
    predicted_label: str | None
    confidence: Decimal | None
    threshold: Decimal
    is_possible_anomaly: bool | None


class ReviewOut(BaseModel):
    sequence: int
    decision: str
    justification: str | None
    reviewed_by: str
    reviewed_at: datetime


class OccurrenceDetail(BaseModel):
    id: str
    project_id: str
    image_id: str
    status: str
    created_at: datetime
    captured_at: datetime | None
    received_at: datetime
    latitude: Decimal | None
    longitude: Decimal | None
    original_filename: str | None
    image_available: bool
    can_review: bool
    analyses: list[AnalysisOut]  # every analysis of the image, oldest first
    reviews: list[ReviewOut]


class ReviewIn(BaseModel):
    decision: Literal["CONFIRMED", "DISCARDED"]
    justification: str | None = None


@router.get("/projects/{project_id}/occurrences")
def list_occurrences(project_id: uuid.UUID, s: DB, user: CurrentUser,
                     status_filter: Annotated[Status | None, Query(alias="status")] = None) -> list[OccurrenceItem]:
    project_for(s, project_id, user)
    reviews = (select(func.count()).where(OccurrenceReview.occurrence_id == Occurrence.id)
               .correlate(Occurrence).scalar_subquery())
    query = (select(Occurrence, Image.captured_at, Image.original_filename, Analysis.confidence, reviews)
             .join(Image, Image.id == Occurrence.image_id)
             .join(Analysis, Analysis.id == Occurrence.origin_analysis_id)
             .where(Occurrence.project_id == project_id)
             .order_by(Occurrence.created_at))
    if status_filter:
        query = query.where(Occurrence.status == status_filter)
    return [OccurrenceItem(id=str(o.id), image_id=str(o.image_id), status=o.status, created_at=o.created_at,
                           captured_at=captured, original_filename=name, confidence=conf, reviews=n)
            for o, captured, name, conf, n in s.execute(query)]


@router.get("/occurrences/{occurrence_id}")
def get_occurrence(occurrence_id: uuid.UUID, s: DB, user: CurrentUser) -> OccurrenceDetail:
    occurrence = _occurrence(s, occurrence_id)
    project, role = project_for(s, occurrence.project_id, user)
    image = s.get(Image, occurrence.image_id)
    analyses = s.execute(select(Analysis, ModelVersion.version_label, ModelVersion.variant, ModelVersion.threshold)
                         .join(ModelVersion, ModelVersion.id == Analysis.model_version_id)
                         .where(Analysis.image_id == image.id).order_by(Analysis.requested_at))
    reviews = s.execute(select(OccurrenceReview, AppUser.name).join(AppUser, AppUser.id == OccurrenceReview.reviewed_by)
                        .where(OccurrenceReview.occurrence_id == occurrence.id).order_by(OccurrenceReview.sequence))
    return OccurrenceDetail(
        id=str(occurrence.id), project_id=str(occurrence.project_id), image_id=str(image.id),
        status=occurrence.status, created_at=occurrence.created_at, captured_at=image.captured_at,
        received_at=image.received_at, latitude=image.latitude, longitude=image.longitude,
        original_filename=image.original_filename, image_available=image.storage_key is not None,
        can_review=can_review(role, user.is_admin) and project.status not in CLOSED,
        analyses=[AnalysisOut(id=str(a.id), model=f"{variant} {label}", status=a.status, requested_at=a.requested_at,
                              predicted_label=a.predicted_label, confidence=a.confidence, threshold=thr,
                              is_possible_anomaly=a.is_possible_anomaly)
                  for a, label, variant, thr in analyses],
        reviews=[ReviewOut(sequence=r.sequence, decision=r.decision, justification=r.justification,
                           reviewed_by=name, reviewed_at=r.reviewed_at) for r, name in reviews])


@router.post("/occurrences/{occurrence_id}/reviews", status_code=status.HTTP_201_CREATED)
def review(occurrence_id: uuid.UUID, body: ReviewIn, s: DB, user: CurrentUser) -> OccurrenceDetail:
    occurrence = _occurrence(s, occurrence_id, lock=True)  # serializes concurrent reviews of the same occurrence
    project, role = project_for(s, occurrence.project_id, user)
    if not can_review(role, user.is_admin):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só o Responsável do projeto ou um Admin revisa ocorrências.")
    if project.status in CLOSED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Projeto concluído ou cancelado não aceita revisões.")  # P22

    sequence = 1 + (s.scalar(select(func.max(OccurrenceReview.sequence))
                             .where(OccurrenceReview.occurrence_id == occurrence.id)) or 0)
    try:
        new_status = status_after_review(sequence, body.decision, body.justification)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    justification = (body.justification or "").strip() or None
    s.add(OccurrenceReview(occurrence_id=occurrence.id, sequence=sequence, decision=body.decision,
                           justification=justification, reviewed_by=user.id))
    before = occurrence.status
    occurrence.status = new_status  # same transaction as the review (data-model 3.13)
    record_user_action(s, user_id=user.id, action="occurrence.reviewed", entity_type="occurrence",
                       entity_id=occurrence.id, organization_id=project.organization_id, project_id=project.id,
                       before={"status": before},
                       after={"status": new_status, "sequence": sequence, "justification": justification})
    s.commit()
    return get_occurrence(occurrence_id, s, user)


def _occurrence(s, occurrence_id: uuid.UUID, lock: bool = False) -> Occurrence:
    query = select(Occurrence).where(Occurrence.id == occurrence_id)
    occurrence = s.scalar(query.with_for_update() if lock else query)
    if occurrence is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ocorrência não encontrada.")
    return occurrence
