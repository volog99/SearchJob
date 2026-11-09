import pytest

from searchjob.cv.privacy_clause import clause_text, needs_clause

ASKS = "Inviare il CV con l'autorizzazione al trattamento dei dati ai sensi del Reg. UE 2016/679"


@pytest.mark.parametrize(("text", "mode", "expected"), [
    (ASKS, "automatica", True),
    ("Si prega di inserire il consenso GDPR", "automatica", True),
    ("Indicare il consenso ex D.Lgs. 196/2003", "automatica", True),
    ("Cercasi magazziniere, inviare CV", "automatica", False),
    ("Cercasi magazziniere, inviare CV", "sempre", True),
    (ASKS, "mai", False),
    (ASKS, None, True),  # impostazione vuota = automatica
])
def test_modes_and_recognition(text: str, mode: str | None, expected: bool) -> None:
    assert needs_clause(text, mode) is expected


def test_texts() -> None:
    it = clause_text("it")
    assert "Regolamento UE 2016/679" in it and "D.Lgs. 101/2018" in it
    assert "Regulation (EU) 2016/679" in clause_text("en")
    assert clause_text("de") == it  # lingua non gestita → italiano
