"""Runs one analysis: image from S3 storage -> active YOLO classifier -> analysis row (+ occurrence if positive)."""
import io
import tempfile
import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from functools import cache
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert

from app.config import settings
from app.images.models import Image
from app.ml_models.models import Analysis, ModelVersion
from app.occurrences.models import Occurrence
from app.session import session_factory
from app.storage import download, get_bytes


def decide(scores: dict[str, float], positive_label: str, threshold: Decimal) -> tuple[str, Decimal, bool]:
    """(predicted label, confidence of the positive label, possible anomaly).

    The confidence is rounded to the stored precision, numeric(5,4), before comparing,
    so the saved row always agrees with its own is_possible_anomaly (RN-OCC-01).
    """
    if positive_label not in scores:
        raise ValueError(f"model output has no '{positive_label}' class: {sorted(scores)}")
    confidence = Decimal(str(scores[positive_label])).quantize(Decimal("0.0001"), ROUND_HALF_UP)
    return max(scores, key=scores.get), confidence, confidence >= threshold


@cache
def _model(weights_key: str):
    from ultralytics import YOLO  # [ml] extra: only the worker loads PyTorch
    path = Path(tempfile.gettempdir()) / "libelula-models" / weights_key
    if not path.exists():
        download(settings().s3_bucket_models, weights_key, path)
    return YOLO(str(path))


def classify(weights_key: str, data: bytes) -> dict[str, float]:
    from PIL import Image as PILImage  # installed with ultralytics
    result = _model(weights_key).predict(PILImage.open(io.BytesIO(data)).convert("RGB"), verbose=False)[0]
    return {result.names[i]: float(p) for i, p in enumerate(result.probs.data.tolist())}


def analyze_image(analysis_id: str) -> None:
    with session_factory()() as s:
        analysis = s.get(Analysis, uuid.UUID(analysis_id))
        if analysis is None or analysis.status != "QUEUED":
            return  # already handled: a retried job must not run twice (RN-AI-13)
        image = s.get(Image, analysis.image_id)
        version = s.get(ModelVersion, analysis.model_version_id)
        analysis.status, image.processing_status = "RUNNING", "PROCESSING"
        s.commit()

        try:
            if image.storage_key is None:
                raise ValueError("image binary was deleted; it must be sent again (RN-AI-16)")
            scores = classify(version.weights_key, get_bytes(settings().s3_bucket_images, image.storage_key))
            label, confidence, positive = decide(scores, version.positive_label, version.threshold)
        except Exception as exc:
            analysis.status, analysis.error_message = "FAILED", str(exc)[:2000]
            analysis.finished_at = datetime.now(UTC)
            if image.processed_at is None:  # a failed reprocessing keeps the earlier result visible
                image.processing_status = "FAILED"
            s.commit()
            raise

        now = datetime.now(UTC)
        analysis.status, analysis.finished_at = "SUCCEEDED", now
        analysis.predicted_label, analysis.confidence, analysis.scores = label, confidence, scores
        analysis.is_possible_anomaly = positive
        image.processing_status, image.processed_at = "PROCESSED", now
        if positive:
            # One occurrence per image (P1); a later positive analysis only adds history
            s.execute(insert(Occurrence)
                      .values(project_id=image.project_id, image_id=image.id, origin_analysis_id=analysis.id)
                      .on_conflict_do_nothing(index_elements=["image_id"]))
        s.commit()
