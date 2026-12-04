"""Creating analyses: used by the upload, by reprocessing and by the analyze-pending command."""
import logging
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.images.models import Image
from app.ml_models.models import Analysis, ModelVersion

log = logging.getLogger(__name__)


def active_version(s: Session) -> ModelVersion | None:
    return s.scalar(select(ModelVersion).where(ModelVersion.is_active))


def queue_analysis(s: Session, image: Image, version: ModelVersion, requested_by: uuid.UUID | None = None) -> Analysis:
    """Adds a QUEUED analysis to the caller's transaction. Enqueue it with enqueue_after_commit once committed."""
    analysis = Analysis(id=uuid.uuid4(), image_id=image.id, model_version_id=version.id, requested_by=requested_by)
    s.add(analysis)
    image.processing_status = "QUEUED"
    return analysis


def enqueue_after_commit(analysis_ids: list[uuid.UUID]) -> None:
    """A Redis failure must not undo a committed upload: the analysis stays QUEUED and
    `python -m app.cli analyze-pending` sends it again."""
    from app.worker.queue import enqueue_analysis
    for analysis_id in analysis_ids:
        try:
            enqueue_analysis(analysis_id)
        except Exception:  # noqa: BLE001 - logged; recovered by analyze-pending
            log.exception("could not enqueue analysis %s", analysis_id)


def reprocess_refusal(project_status: str, storage_status: str, has_active_version: bool, busy: bool) -> str | None:
    """Why an image cannot be reprocessed now, or None when it can (P20, P22, P25)."""
    if project_status != "ACTIVE":
        return "Projeto arquivado, concluído ou cancelado não aceita reprocessamento."
    if storage_status == "DELETED":
        return "O arquivo desta imagem foi removido; reenvie o mesmo arquivo para reprocessar."
    if not has_active_version:
        return "Não há versão de modelo ativa para reprocessar."
    if busy:
        return "Esta imagem já tem uma análise na fila ou em andamento."
    return None
