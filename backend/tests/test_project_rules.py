import pytest
from pydantic import TypeAdapter, ValidationError

from app.projects.rules import check_keeps_responsavel, check_timezone, check_transition
from app.schemas import Email, Name


@pytest.mark.parametrize("current,new", [("ACTIVE", "ARCHIVED"), ("ARCHIVED", "ACTIVE"), ("ACTIVE", "COMPLETED"),
                                         ("ARCHIVED", "CANCELLED")])
def test_allowed_transitions(current, new):
    check_transition(current, new)


@pytest.mark.parametrize("current,new", [("COMPLETED", "ACTIVE"), ("CANCELLED", "ARCHIVED"), ("ACTIVE", "ACTIVE"),
                                         ("COMPLETED", "CANCELLED")])
def test_final_and_same_status_are_blocked(current, new):
    with pytest.raises(ValueError):
        check_transition(current, new)


def test_open_project_keeps_a_responsavel():
    check_keeps_responsavel("ACTIVE", ["VISUALIZADOR", "RESPONSAVEL"])
    with pytest.raises(ValueError):
        check_keeps_responsavel("ARCHIVED", ["VISUALIZADOR"])
    check_keeps_responsavel("COMPLETED", [])  # closed projects are not held to it


def test_timezone_must_be_iana():
    assert check_timezone("America/Sao_Paulo") == "America/Sao_Paulo"
    for bad in ("Brasil/Goiania", "../etc/passwd", ""):
        with pytest.raises(ValueError):
            check_timezone(bad)


def test_input_types():
    assert TypeAdapter(Email).validate_python("  Ana@Exemplo.COM ") == "ana@exemplo.com"
    assert TypeAdapter(Name).validate_python("  Obra A ") == "Obra A"
    for bad in ("sem-arroba", "a@b", "a b@c.d"):
        with pytest.raises(ValidationError):
            TypeAdapter(Email).validate_python(bad)
    with pytest.raises(ValidationError):
        TypeAdapter(Name).validate_python("   ")
