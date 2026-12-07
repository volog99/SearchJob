"""T9 (spec funzioni prima del collaudo §2.8): requisiti tipici dei bandi (età, cittadinanza, albo) a regole, solo in
locale. Le regole dei concorsi non cambiano i requisiti né il punteggio degli annunci comuni."""

from datetime import date

import pytest

from searchjob.jobs.age_limit import age_limit
from searchjob.jobs.requirements import (
    extract_concorso_requirements,
    extract_requirements,
)
from searchjob.jobs.requirements_check import check_requirement
from searchjob.profiles.sheet import Sheet

TODAY = date(2026, 12, 7)
BANDO = ("Requisiti: cittadinanza italiana o di uno degli Stati membri dell'Unione europea; età non superiore a "
         "35 anni; iscrizione all'Albo dei Periti Finti; diploma di perito industriale.")
FULL = Sheet.model_validate({"basics": {"birthDate": "1995-03-01", "citizenship": "Italiana"},
                             "albi": [{"nome": "Albo dei Periti Finti", "provincia": "Valdinera", "numero": "PF-1"}]})


def _kinds(text: str) -> dict[str, str]:
    return {r["tipo"]: r["valore"] for r in extract_concorso_requirements(text)}


def test_bando_requirements_extracted() -> None:
    kinds = _kinds(BANDO)
    assert kinds["eta"] == "35" and kinds["cittadinanza"] == "UE" and kinds["titolo"] == "diploma"
    assert "periti finti" in kinds["albo"].lower()


@pytest.mark.parametrize(("text", "albo"), [
    ("iscrizione all'Ordine degli Ingegneri della provincia di residenza", "Ordine degli Ingegneri"),
    ("iscrizione all'albo degli infermieri (OPI);", "albo degli infermieri"),
    ("Iscrizione all'Ordine dei Medici Chirurghi e degli Odontoiatri.", "Ordine dei Medici Chirurghi"),
    ("iscrizione al relativo albo professionale, ove esistente", "albo professionale"),
])
def test_albo_wordings(text: str, albo: str) -> None:
    assert _kinds(text)["albo"] == albo


def test_only_italian_citizenship() -> None:
    assert _kinds("È richiesta la cittadinanza italiana.")["cittadinanza"] == "italiana"


@pytest.mark.parametrize("text", [
    "Il bando è pubblicato all'albo pretorio online del Comune.",  # albo pretorio: non è un'iscrizione
    "Ordine del giorno n. 4: approvazione del bilancio.",
    "Per le forniture serve l'iscrizione all'albo fornitori dell'ente.",  # gara, non concorso
    "Corso di lingua italiana per stranieri, durata non superiore a 36 mesi.",  # né cittadinanza né età
    "Età non inferiore a 18 anni.",  # minimo, non limite
])
def test_false_positives(text: str) -> None:
    assert not {"eta", "cittadinanza", "albo"} & set(_kinds(text))


def test_age_limit_concorso_wording() -> None:
    assert age_limit("età non superiore a 35 anni") == 35
    assert age_limit("contratto di durata non superiore a 36 mesi") is None


def test_ordinary_ads_unchanged() -> None:
    """Le regole dei concorsi stanno a parte: un annuncio comune non ottiene età, cittadinanza o albo."""
    reqs, _ = extract_requirements(BANDO)
    assert not {"eta", "cittadinanza", "albo"} & {r["tipo"] for r in reqs}


@pytest.mark.parametrize(("req", "sheet", "expected"), [
    ({"tipo": "eta", "valore": "35"}, FULL, "ok"),
    ({"tipo": "eta", "valore": "30"}, FULL, "missing"),
    ({"tipo": "cittadinanza", "valore": "italiana"}, FULL, "ok"),
    ({"tipo": "cittadinanza", "valore": "UE"}, FULL, "ok"),
    ({"tipo": "cittadinanza", "valore": "UE"}, Sheet.model_validate({"basics": {"citizenship": "francese"}}), "ok"),
    ({"tipo": "cittadinanza", "valore": "italiana"}, Sheet.model_validate({"basics": {"citizenship": "Utopiana"}}),
     "missing"),
    # fuori dall'UE il bando può ammettere familiari e soggiornanti di lungo periodo (art. 38 D.Lgs. 165/2001)
    ({"tipo": "cittadinanza", "valore": "UE"}, Sheet.model_validate({"basics": {"citizenship": "Utopiana"}}),
     "unknown"),
    ({"tipo": "albo", "valore": "Albo dei Periti Finti"}, FULL, "ok"),
    ({"tipo": "albo", "valore": "Ordine degli Ingegneri"}, FULL, "missing"),
    ({"tipo": "albo", "valore": "albo professionale"}, FULL, "unknown"),  # quale albo non si sa
    # sovrapposizione parziale («Periti Industriali» contro «Periti Finti»): non si esclude
    ({"tipo": "albo", "valore": "Albo dei Periti Industriali"}, FULL, "unknown"),
    ({"tipo": "cittadinanza", "valore": "Unione europea"}, FULL, "ok"),
    ({"tipo": "cittadinanza", "valore": "comunitaria"}, Sheet.model_validate({"basics": {"citizenship": "Utopiana"}}),
     "unknown"),
])
def test_check_new_kinds(req: dict, sheet: Sheet, expected: str) -> None:
    assert check_requirement(req, sheet, today=TODAY) == expected


@pytest.mark.parametrize("kind", ["eta", "cittadinanza", "albo"])
def test_empty_profile_is_unknown(kind: str) -> None:
    for req in extract_concorso_requirements(BANDO):
        if req["tipo"] == kind:
            assert check_requirement(req, Sheet(), today=TODAY) == "unknown"
