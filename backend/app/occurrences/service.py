DECISIONS = ("CONFIRMED", "DISCARDED")


def status_after_review(sequence: int, decision: str, justification: str | None) -> str:
    """Occurrence status after review number `sequence` (RN-OCC-04/08).

    The first review sets CONFIRMED/DISCARDED; any later one is a correction, needs a justification
    and sets REVIEWED_CONFIRMED/REVIEWED_DISCARDED.
    """
    if decision not in DECISIONS:
        raise ValueError("decisão deve ser CONFIRMED ou DISCARDED")
    if sequence == 1:
        return decision
    if not (justification or "").strip():
        raise ValueError("a correção de uma revisão exige justificativa")
    return f"REVIEWED_{decision}"
