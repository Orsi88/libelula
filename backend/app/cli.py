"""Administration from the terminal, until the admin screens exist.

python -m app.cli init-storage
python -m app.cli create-admin --email ana@exemplo.com --name "Ana"
python -m app.cli seed-demo --admin ana@exemplo.com
python -m app.cli register-model --weights best.pt --metrics libelula_metrics.json --admin ana@exemplo.com --activate
python -m app.cli analyze-pending
"""
import argparse
import json
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import exists, select, update

from app.audit.service import record_user_action
from app.auth.security import hash_password, temporary_password
from app.config import settings
from app.images.models import Image
from app.ml_models.models import Analysis, Model, ModelVersion
from app.ml_models.service import active_version, enqueue_after_commit, queue_analysis
from app.organizations.models import Organization, OrganizationMembership
from app.projects.models import Project, ProjectMember
from app.session import session_factory
from app.storage import ensure_buckets, put_bytes
from app.users.models import AppUser

METRIC_KEYS = ("val", "test", "test_at_0.5", "test_by_surface")


def _admin(s, email: str) -> AppUser:
    user = s.scalar(select(AppUser).where(AppUser.email == email.strip().lower()))
    if user is None or not user.is_admin or user.status != "ACTIVE":
        sys.exit(f"{email}: não é um Admin ativo")
    return user


def init_storage(_a) -> None:
    created = ensure_buckets()
    print(f"Buckets criados: {', '.join(created)}" if created else "Buckets já existiam.")


def create_admin(a) -> None:
    with session_factory()() as s:
        email = a.email.strip().lower()
        if s.scalar(select(AppUser.id).where(AppUser.email == email)):
            sys.exit(f"{email} já existe")
        password = temporary_password()
        s.add(AppUser(email=email, name=a.name, password_hash=hash_password(password), is_admin=True,
                      must_change_password=True))
        s.commit()
    print(f"Admin {email} criado. Senha temporária (troca obrigatória no primeiro login): {password}")


def seed_demo(a) -> None:
    """An organization and a project with the Admin as Responsável, enough to try upload and review."""
    with session_factory()() as s:
        admin = _admin(s, a.admin)
        org = Organization(name=a.organization)
        s.add(org)
        s.flush()
        s.add(OrganizationMembership(organization_id=org.id, user_id=admin.id, started_by=admin.id))
        project = Project(organization_id=org.id, name=a.project, timezone=a.timezone, created_by=admin.id)
        s.add(project)
        s.flush()
        s.add(ProjectMember(project_id=project.id, user_id=admin.id, role="RESPONSAVEL", started_by=admin.id))
        s.commit()
        print(f"Projeto '{project.name}' ({project.id}) criado com {admin.email} como Responsável.")


def register_model(a) -> None:
    m = json.loads(Path(a.metrics).read_text(encoding="utf-8"))
    threshold = Decimal(str(m["val"]["threshold"])).quantize(Decimal("0.001"))  # chosen on validation
    with session_factory()() as s:
        admin = _admin(s, a.admin)
        model = s.scalar(select(Model).where(Model.name == a.name))
        if model is None:
            model = Model(name=a.name, task="CLASSIFICATION")
            s.add(model)
            s.flush()
        weights_key = f"{a.name}/{a.version}/{Path(a.weights).name}"
        version = ModelVersion(
            model_id=model.id, version_label=a.version, variant=Path(m["model"]).stem, labels=a.labels.split(","),
            positive_label=a.positive, threshold=threshold, weights_key=weights_key,
            metrics={k: m[k] for k in METRIC_KEYS if k in m},
            training_metadata={k: v for k, v in m.items() if k not in METRIC_KEYS}, registered_by=admin.id)
        s.add(version)
        s.flush()  # a repeated version label fails here, before the weights are uploaded
        put_bytes(settings().s3_bucket_models, weights_key, Path(a.weights).read_bytes(), "application/octet-stream")
        if a.activate:
            previous = active_version(s)
            s.execute(update(ModelVersion).where(ModelVersion.is_active).values(is_active=False))
            s.flush()  # one active version globally (RN-AI-05)
            version.is_active, version.activated_at = True, datetime.now(UTC)
            record_user_action(s, user_id=admin.id, action="model_version.activated", entity_type="model_version",
                               entity_id=version.id, before={"active": str(previous.id) if previous else None},
                               after={"active": str(version.id)})
        s.commit()
        print(f"{a.name} {a.version} registrado (limiar {threshold}){' e ativado' if a.activate else ''}.")
    if a.analyze_pending:
        analyze_pending(a)


def analyze_pending(_a) -> None:
    """Queues images received while no model was active (P11) and re-sends analyses stuck in QUEUED."""
    with session_factory()() as s:
        version = active_version(s)
        new = []
        if version:
            images = s.scalars(select(Image).join(Project, Project.id == Image.project_id).where(
                Image.processing_status == "RECEIVED", Image.storage_status != "DELETED",
                Project.status == "ACTIVE",  # closed or archived projects take no new analyses (RN-PRJ-14/16)
                ~exists().where(Analysis.image_id == Image.id)))
            new = [queue_analysis(s, image, version).id for image in images]
            s.commit()
        stuck = list(s.scalars(select(Analysis.id).where(Analysis.status == "QUEUED", Analysis.id.not_in(new))))
    enqueue_after_commit(new + stuck)
    print(f"{len(new)} imagem(ns) sem análise enfileirada(s); {len(stuck)} análise(s) reenviada(s) à fila."
          + ("" if version else " Nenhum modelo ativo: imagens novas continuam aguardando."))


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(required=True)

    c = sub.add_parser("init-storage", help="create the S3 buckets")
    c.set_defaults(run=init_storage)

    c = sub.add_parser("create-admin")
    c.add_argument("--email", required=True)
    c.add_argument("--name", required=True)
    c.set_defaults(run=create_admin)

    c = sub.add_parser("seed-demo")
    c.add_argument("--admin", required=True, help="e-mail of an active Admin")
    c.add_argument("--organization", default="Organização demo")
    c.add_argument("--project", default="Projeto demo")
    c.add_argument("--timezone", default="America/Sao_Paulo")
    c.set_defaults(run=seed_demo)

    c = sub.add_parser("register-model")
    c.add_argument("--weights", required=True, help="best.pt from the notebook run")
    c.add_argument("--metrics", required=True, help="libelula_metrics.json from the same run")
    c.add_argument("--admin", required=True, help="e-mail of an active Admin")
    c.add_argument("--name", default="libelula-crack")
    c.add_argument("--version", default="v1")
    c.add_argument("--labels", default="crack,no_crack")
    c.add_argument("--positive", default="crack")
    c.add_argument("--activate", action="store_true")
    c.add_argument("--analyze-pending", action="store_true")
    c.set_defaults(run=register_model)

    c = sub.add_parser("analyze-pending")
    c.set_defaults(run=analyze_pending)

    args = p.parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
