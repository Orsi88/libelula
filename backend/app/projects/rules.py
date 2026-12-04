"""Project rules that a CHECK cannot hold (docs/data-model.md section 4). Pure functions."""
from collections.abc import Iterable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

FINAL = {"COMPLETED", "CANCELLED"}  # RN-PRJ-13
OPEN = {"ACTIVE", "ARCHIVED"}  # must keep an active Responsável (RN-PRJ-04/05)
TRANSITIONS = {  # P15
    "ACTIVE": {"ARCHIVED", "COMPLETED", "CANCELLED"},
    "ARCHIVED": {"ACTIVE", "COMPLETED", "CANCELLED"},
}
ROLES = ("RESPONSAVEL", "VISUALIZADOR")


def check_transition(current: str, new: str) -> None:
    if current in FINAL:
        raise ValueError("projeto concluído ou cancelado não muda mais de situação")
    if new not in TRANSITIONS.get(current, set()):
        raise ValueError(f"mudança de situação não permitida: {current} → {new}")


def check_keeps_responsavel(status: str, roles_after: Iterable[str]) -> None:
    if status in OPEN and "RESPONSAVEL" not in roles_after:
        raise ValueError("o projeto precisa de pelo menos um Responsável ativo")


def check_timezone(name: str) -> str:
    """IANA name such as America/Sao_Paulo (RN-PRJ-02)."""
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"fuso horário desconhecido: {name}") from exc
    return name
