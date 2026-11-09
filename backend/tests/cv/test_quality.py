from searchjob.cv.quality import quality
from searchjob.profiles.sheet import Sheet


def _kinds(report) -> list[str]:  # noqa: ANN001
    return [s.kind for s in report.suggestions]


GOOD = Sheet.model_validate({
    "basics": {"summary": "Magazziniere con 8 anni di esperienza nella logistica."},
    "work": [{"name": "Ditta Finta", "position": "Magazziniere", "startDate": "2020-01", "endDate": "2024-06",
              "highlights": ["Gestivo 300 spedizioni al giorno con il gestionale SAP"]},
             {"name": "Altra Ditta", "position": "Mulettista", "startDate": "2016-03", "endDate": "2019-12",
              "highlights": ["Ridotto del 20% i tempi di carico"]}],
})
TEXT = "Mario Finto · mario@esempio.it · 333 1234567"


def test_good_cv_scores_full() -> None:
    report = quality(GOOD, TEXT)
    assert report.score == 100 and report.suggestions == []


def test_one_case_per_rule() -> None:
    sheet = Sheet.model_validate({
        "basics": {"summary": "Professionista dinamico e team player."},
        "work": [{"name": "A", "position": "Addetto", "startDate": "2020-01", "endDate": "2022-12",
                  "highlights": ["Mi occupavo di gestione del magazzino",
                                 "Attività varie " + "di supporto operativo " * 12]},
                 {"name": "B", "position": "Addetto", "startDate": "2022-06", "endDate": "2021-01"},
                 {"name": "C", "position": "Addetto", "startDate": "2010-01", "endDate": "2012-01"}],
    })
    report = quality(sheet, "Mario Finto")
    kinds = _kinds(report)
    assert kinds.count("cliche") == 2 and "debole" in kinds and "lungo" in kinds and "senza_numeri" in kinds
    assert "date" in kinds  # fine prima dell'inizio
    assert "buco" in kinds  # 2012 → 2020
    assert kinds.count("contatti") == 2  # mancano sia l'email sia il telefono nel CV finale
    debole = next(s for s in report.suggestions if s.kind == "debole")
    assert "Gestivo" in debole.text
    assert 0 <= report.score < 100


def test_overlapping_dates() -> None:
    sheet = Sheet.model_validate({"work": [
        {"name": "A", "position": "x", "startDate": "2020-01", "endDate": "2022-12", "highlights": ["Fatto 3 cose"]},
        {"name": "B", "position": "y", "startDate": "2021-06", "endDate": "2023-01", "highlights": ["Fatto 4 cose"]}]})
    report = quality(sheet, TEXT)
    assert _kinds(report) == ["date"]
    assert "sovrapp" in report.suggestions[0].text


def test_gap_is_informative_only() -> None:
    sheet = Sheet.model_validate({"work": [
        {"name": "A", "position": "x", "startDate": "2015-01", "endDate": "2016-01", "highlights": ["Fatto 3 cose"]},
        {"name": "B", "position": "y", "startDate": "2018-01", "endDate": "present", "highlights": ["Fatto 4 cose"]}]})
    report = quality(sheet, TEXT)
    assert _kinds(report) == ["buco"] and report.score == 100


def test_empty_cv_does_not_crash() -> None:
    report = quality(Sheet(), "")
    assert 0 <= report.score <= 100 and "vuoto" in _kinds(report)
    assert quality(Sheet(), None).score <= 100  # senza testo finale: niente controllo dei contatti


def test_overlap_with_earlier_long_job() -> None:
    sheet = Sheet.model_validate({"work": [
        {"name": "A", "position": "Lungo", "startDate": "2015-01", "endDate": "2020-01", "highlights": ["Fatto 1"]},
        {"name": "B", "position": "Breve", "startDate": "2016-01", "endDate": "2016-06", "highlights": ["Fatto 2"]},
        {"name": "C", "position": "Dentro", "startDate": "2018-01", "endDate": "2018-06", "highlights": ["Fatto 3"]}]})
    texts = [s.text for s in quality(sheet, TEXT).suggestions]
    assert any("Dentro" in t for t in texts)  # C è dentro A anche se B sta in mezzo
