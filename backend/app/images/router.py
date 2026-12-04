import hashlib
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.audit.service import record_user_action
from app.auth.deps import DB, CurrentUser
from app.config import settings
from app.images.inspect import MAX_BYTES, display_copy, inspect
from app.images.models import Image
from app.ml_models.models import Analysis, ModelVersion
from app.occurrences.models import Occurrence
from app.users.models import AppUser
from app.ml_models.service import active_version, enqueue_after_commit, queue_analysis, reprocess_refusal
from app.projects.access import can_reprocess, can_upload, project_for
from app.storage import get_bytes, put_bytes

router = APIRouter(tags=["images"])


class UploadResult(BaseModel):
    filename: str | None
    status: Literal["accepted", "duplicate", "rejected"]
    image_id: str | None = None
    reason: str | None = None
    analysis_queued: bool = False


@router.post("/projects/{project_id}/images")
async def upload(project_id: uuid.UUID, files: list[UploadFile], s: DB, user: CurrentUser,
                 origin: Annotated[Literal["UPLOAD", "APP_CAPTURE"], Form()] = "UPLOAD") -> list[UploadResult]:
    """One or more files; each is accepted, reported as duplicate or rejected on its own (batch summary).
    APP_CAPTURE = photo taken with the PWA camera; UPLOAD = file chosen from the device (RN-IMG-01)."""
    project, role = project_for(s, project_id, user)
    if not can_upload(role):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só membros do projeto enviam imagens.")
    if project.status != "ACTIVE":
        raise HTTPException(status.HTTP_409_CONFLICT, "Este projeto não recebe novas imagens.")  # RN-PRJ-14/16
    org_id, tz = project.organization_id, project.timezone

    results, to_enqueue = [], []
    for f in files:
        data = await f.read(MAX_BYTES + 1)
        result, analysis_id = _store_one(s, user.id, origin, project_id, org_id, tz, f.filename, data)
        results.append(result)
        if analysis_id:
            to_enqueue.append(analysis_id)
    enqueue_after_commit(to_enqueue)
    return results


def _store_one(s, user_id, origin, project_id, org_id, tz, filename, data) -> tuple[UploadResult, uuid.UUID | None]:
    """Commits one file on its own, so a bad file never undoes the others. Returns the analysis to enqueue."""
    def rejected(reason):
        return UploadResult(filename=filename, status="rejected", reason=reason), None

    if not data:
        return rejected("arquivo vazio")
    if len(data) > MAX_BYTES:
        return rejected("arquivo maior que 20 MB")
    try:
        info = inspect(data, tz)
    except ValueError as exc:
        return rejected(str(exc))

    sha = hashlib.sha256(data).hexdigest()

    def duplicate():
        existing = s.scalar(select(Image.id).where(Image.project_id == project_id, Image.sha256 == sha))
        return UploadResult(filename=filename, status="duplicate", image_id=str(existing),
                            reason="esta imagem já foi enviada a este projeto"), None

    if s.scalar(select(Image.id).where(Image.project_id == project_id, Image.sha256 == sha)):
        return duplicate()  # RN-IMG-16

    image_id = uuid.uuid4()
    image = Image(id=image_id, organization_id=org_id, project_id=project_id, origin=origin,
                  captured_by=user_id if origin == "APP_CAPTURE" else None,
                  uploaded_by=user_id if origin == "UPLOAD" else None,
                  captured_at=info.captured_at, latitude=info.latitude, longitude=info.longitude,
                  exif_metadata=info.exif, sha256=sha, mime_type=info.mime_type, size_bytes=len(data),
                  original_filename=filename, storage_key=f"{project_id}/{image_id}.{info.extension}")
    s.add(image)
    try:
        s.flush()
    except IntegrityError:
        s.rollback()  # the same file arrived concurrently
        return duplicate()

    try:
        put_bytes(settings().s3_bucket_images, image.storage_key, data, info.mime_type)
    except Exception:  # noqa: BLE001 - reported per file, the batch goes on
        s.rollback()
        return rejected("falha ao guardar a imagem; tente de novo")

    version = active_version(s)
    analysis = queue_analysis(s, image, version) if version else None  # none active: stays RECEIVED (P11)
    record_user_action(s, user_id=user_id, action="image.uploaded", entity_type="image", entity_id=image_id,
                       organization_id=org_id, project_id=project_id,
                       after={"origin": origin, "sha256": sha, "filename": filename, "size_bytes": len(data)})
    s.commit()
    return (UploadResult(filename=filename, status="accepted", image_id=str(image_id),
                         analysis_queued=analysis is not None),
            analysis.id if analysis else None)


@router.get("/images/{image_id}/file")
def image_file(image_id: uuid.UUID, s: DB, user: CurrentUser) -> Response:
    image = s.get(Image, image_id)
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Imagem não encontrada.")
    project_for(s, image.project_id, user)  # 404 when the user cannot see the project
    if image.storage_key is None:
        raise HTTPException(status.HTTP_410_GONE, "O arquivo desta imagem já foi removido.")  # RN-STO-03
    # P24: only a reduced copy, generated on each request. ponytail: not stored; cache it if viewing gets heavy
    return Response(display_copy(get_bytes(settings().s3_bucket_images, image.storage_key)), media_type="image/jpeg",
                    headers={"Cache-Control": "private, max-age=3600", "Content-Disposition": "inline"})


class LatestAnalysis(BaseModel):
    status: str
    confidence: Decimal | None
    is_possible_anomaly: bool | None
    model: str


class ImageItem(BaseModel):
    id: str
    original_filename: str | None
    origin: str
    captured_at: datetime | None
    received_at: datetime
    processing_status: str
    storage_status: str
    sha256: str
    size_bytes: int
    analysis: LatestAnalysis | None
    occurrence_id: str | None
    occurrence_status: str | None


@router.get("/projects/{project_id}/images")
def list_images(project_id: uuid.UUID, s: DB, user: CurrentUser) -> list[ImageItem]:
    """Every image of the project, newest first, with its latest analysis and occurrence (P-01, P-03)."""
    # ponytail: whole project in one response; paginate when projects reach tens of thousands of images
    project_for(s, project_id, user)
    latest: dict[uuid.UUID, LatestAnalysis] = {}
    rows = s.execute(select(Analysis, ModelVersion.variant, ModelVersion.version_label)
                     .join(ModelVersion, ModelVersion.id == Analysis.model_version_id)
                     .join(Image, Image.id == Analysis.image_id)
                     .where(Image.project_id == project_id).order_by(Analysis.requested_at))
    for a, variant, label in rows:  # ordered by time, so the last one wins
        latest[a.image_id] = LatestAnalysis(status=a.status, confidence=a.confidence,
                                            is_possible_anomaly=a.is_possible_anomaly, model=f"{variant} {label}")
    occurrences = dict(s.execute(select(Occurrence.image_id, Occurrence).where(Occurrence.project_id == project_id)).all())
    images = s.scalars(select(Image).where(Image.project_id == project_id).order_by(Image.received_at.desc()))
    return [ImageItem(id=str(i.id), original_filename=i.original_filename, origin=i.origin, captured_at=i.captured_at,
                      received_at=i.received_at, processing_status=i.processing_status, storage_status=i.storage_status,
                      sha256=i.sha256, size_bytes=i.size_bytes, analysis=latest.get(i.id),
                      occurrence_id=str(occurrences[i.id].id) if i.id in occurrences else None,
                      occurrence_status=occurrences[i.id].status if i.id in occurrences else None)
            for i in images]


class ImageAnalysis(BaseModel):
    id: str
    status: str
    model: str
    threshold: Decimal
    requested_at: datetime
    finished_at: datetime | None
    predicted_label: str | None
    confidence: Decimal | None
    is_possible_anomaly: bool | None
    error_message: str | None


class ImageDetail(ImageItem):
    project_id: str
    mime_type: str
    processed_at: datetime | None
    latitude: Decimal | None
    longitude: Decimal | None
    location_accuracy_m: Decimal | None
    exif_metadata: dict | None
    sent_by: str | None  # who captured (APP_CAPTURE) or uploaded (UPLOAD)
    analyses: list[ImageAnalysis]
    active_model: str | None
    active_threshold: Decimal | None


@router.get("/images/{image_id}")
def get_image(image_id: uuid.UUID, s: DB, user: CurrentUser) -> ImageDetail:
    """Everything about one image (P-04): identity, the three instants, location, EXIF, storage and every analysis."""
    image = s.get(Image, image_id)
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Imagem não encontrada.")
    project_for(s, image.project_id, user)  # 404 when the user cannot see the project
    rows = s.execute(select(Analysis, ModelVersion.variant, ModelVersion.version_label, ModelVersion.threshold)
                     .join(ModelVersion, ModelVersion.id == Analysis.model_version_id)
                     .where(Analysis.image_id == image.id).order_by(Analysis.requested_at.desc())).all()
    analyses = [ImageAnalysis(id=str(a.id), status=a.status, model=f"{v} {label}", threshold=thr, requested_at=a.requested_at,
                              finished_at=a.finished_at, predicted_label=a.predicted_label, confidence=a.confidence,
                              is_possible_anomaly=a.is_possible_anomaly, error_message=a.error_message)
                for a, v, label, thr in rows]
    occurrence = s.scalar(select(Occurrence).where(Occurrence.image_id == image.id))
    sender = image.captured_by or image.uploaded_by
    version = active_version(s)
    latest = analyses[0] if analyses else None
    return ImageDetail(
        id=str(image.id), project_id=str(image.project_id), original_filename=image.original_filename, origin=image.origin,
        captured_at=image.captured_at, received_at=image.received_at, processed_at=image.processed_at,
        processing_status=image.processing_status, storage_status=image.storage_status, sha256=image.sha256,
        size_bytes=image.size_bytes, mime_type=image.mime_type, latitude=image.latitude, longitude=image.longitude,
        location_accuracy_m=image.location_accuracy_m, exif_metadata=image.exif_metadata,
        sent_by=s.get(AppUser, sender).name if sender else None,
        analysis=LatestAnalysis(status=latest.status, confidence=latest.confidence,
                                is_possible_anomaly=latest.is_possible_anomaly, model=latest.model) if latest else None,
        occurrence_id=str(occurrence.id) if occurrence else None,
        occurrence_status=occurrence.status if occurrence else None, analyses=analyses,
        active_model=f"{version.variant} {version.version_label}" if version else None,
        active_threshold=version.threshold if version else None)


@router.post("/images/{image_id}/reprocess", status_code=status.HTTP_202_ACCEPTED)
def reprocess(image_id: uuid.UUID, s: DB, user: CurrentUser) -> ImageDetail:
    """New analysis with the active version (P19); earlier analyses and human decisions stay as they are."""
    image = s.scalar(select(Image).where(Image.id == image_id).with_for_update())  # one request at a time per image
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Imagem não encontrada.")
    project, role = project_for(s, image.project_id, user)
    if not can_reprocess(role, user.is_admin):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só o Responsável do projeto ou um Admin reprocessa imagens.")
    version = active_version(s)
    busy = s.scalar(select(Analysis.id).where(Analysis.image_id == image.id,
                                              Analysis.status.in_(("QUEUED", "RUNNING"))).limit(1)) is not None
    refusal = reprocess_refusal(project.status, image.storage_status, version is not None, busy)
    if refusal:
        raise HTTPException(status.HTTP_409_CONFLICT, refusal)
    analysis = queue_analysis(s, image, version, requested_by=user.id)
    record_user_action(s, user_id=user.id, action="image.reprocess_requested", entity_type="image", entity_id=image.id,
                       organization_id=project.organization_id, project_id=project.id,
                       after={"analysis_id": str(analysis.id), "model_version_id": str(version.id)})
    s.commit()
    enqueue_after_commit([analysis.id])
    return get_image(image_id, s, user)
