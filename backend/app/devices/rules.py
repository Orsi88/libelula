"""Device and collection rules without the database (RN-DEV, RN-COL, P26-P29)."""
import hashlib
import re
import secrets
from datetime import time

from app.collection.models import INTERVALS_S


def next_code(last: str | None) -> str:
    """DEV-000001, sequential per organization (spec §14.1); the caller holds the organization lock."""
    n = int(re.fullmatch(r"DEV-(\d+)", last).group(1)) + 1 if last else 1
    return f"DEV-{n:06d}"


def new_credential() -> tuple[str, str]:
    """(secret shown once, hash kept). A random 256-bit token needs no slow hash (RN-DEV-17/19)."""
    secret = "cred_" + secrets.token_urlsafe(32)
    return secret, credential_hash(secret)


def credential_hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def allocation_refusal(registration: str, operational: str, allocated: bool, project_status: str) -> str | None:
    """Why the device cannot go to the project now (RN-DEV-05, RN-PRJ-14/16, D-11), or None."""
    if project_status != "ACTIVE":
        return "Só projetos ativos recebem dispositivos."
    if registration != "ACTIVE":
        return "Dispositivo inativo não pode ser alocado."
    if operational != "OPERATIONAL":
        return "Só dispositivos operacionais podem ser alocados; este está em manutenção ou indisponível."
    if allocated:
        return "Este dispositivo já está alocado a um projeto; use a transferência."
    return None


def check_collection(days: list[int], start: time, end: time, interval: int) -> list[int]:
    """Validated, sorted days (RN-COL-02/03/04, P4). Raises ValueError with the reason."""
    if not days or any(d not in range(1, 8) for d in days):
        raise ValueError("escolha ao menos um dia da semana")
    if not start < end:
        raise ValueError("a janela termina antes de começar; ela não pode atravessar a meia-noite")
    if interval not in INTERVALS_S:
        raise ValueError("intervalo deve ser 10 s, 30 s, 1, 5, 10 ou 30 min")
    return sorted(set(days))


FUTURE_TOLERANCE_S = 300  # a device clock may run a little ahead; more than 5 min is refused


def capture_refusal(captured_at_utc, now_utc, allocated_at_utc, local_day: int, local_time: time,
                    version_days: list[int] | None, start: time | None, end: time | None) -> str | None:
    """Why an automatic capture is refused (RN-IMG-08, P31), or None.

    local_day/local_time are captured_at in the project's time zone; version_* is the collection version
    in force at captured_at (None when the project had none).
    """
    if (captured_at_utc - now_utc).total_seconds() > FUTURE_TOLERANCE_S:
        return "data de captura no futuro; confira o relógio do dispositivo"
    if captured_at_utc < allocated_at_utc:
        return "capturada antes da alocação vigente"
    if version_days is None:
        return "o projeto não tem coleta definida"
    if local_day not in version_days or not start <= local_time < end:
        return "fora da janela de coleta do projeto"
    return None
