"""Punteggio ATS del CV per un annuncio (spec Fase 11 §E.1): pesi di Resume-Matcher, titoli in italiano."""

from searchjob.cv.ats import WEIGHTS, AtsTarget, ats_report, target_from_text
from searchjob.profiles.sheet import Sheet

FULL = Sheet.model_validate({
    "basics": {"name": "Marco Bianchi", "label": "Carrellista", "email": "m@esempio.it", "phone": "+39 333 0000000",
               "summary": "Carrellista con patentino e 6 anni in logistica"},
    "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03",
              "highlights": ["Carico e scarico con carrello frontale", "Gestione giacenze con WMS"]}],
    "education": [{"institution": "Istituto Tecnico", "studyType": "Diploma", "endDate": "2015"}],
    "skills": [{"name": "Carrelli elevatori"}, {"name": "WMS"}],
})
TARGET = AtsTarget(title="Carrellista", keywords=["carrelli elevatori", "WMS", "SAP", "turni"])


def test_weights_match_resume_matcher() -> None:
    assert WEIGHTS == {"parole": 0.40, "competenze": 0.20, "titolo": 0.15, "sezioni": 0.15, "date": 0.10}


def test_full_report_scores_and_lists_missing_keywords() -> None:
    report = ats_report(FULL, TARGET)
    assert report.parts["titolo"] == 100 and report.parts["sezioni"] == 100 and report.parts["date"] == 100
    assert report.matched == ["carrelli elevatori", "wms"] and report.missing == ["sap", "turni"]
    assert report.parts["parole"] == 50 and report.parts["competenze"] == 50
    assert report.score == round(0.4 * 50 + 0.2 * 50 + 0.15 * 100 + 0.15 * 100 + 0.1 * 100)
    assert any("sap" in t.lower() for t in report.tips)


def test_title_only_in_summary_scores_75_and_suggests_headline() -> None:
    sheet = FULL.model_copy(update={"basics": FULL.basics.model_copy(update={"label": "Magazziniere"})})
    report = ats_report(sheet, TARGET)
    assert report.parts["titolo"] == 75 and any("«Carrellista»" in t for t in report.tips)


def test_empty_profile_does_not_break_and_explains() -> None:
    report = ats_report(Sheet(), TARGET)
    assert 0 <= report.score < 20 and report.parts["date"] is None and report.tips


def test_no_target_keywords_weights_only_scorable_parts() -> None:
    report = ats_report(FULL, AtsTarget(title=None, keywords=[]))
    assert report.parts["parole"] is None and report.parts["titolo"] is None and report.score == 100


def test_target_from_pasted_ad_text() -> None:
    ad = ("Carrellista\nLogistica Sud cerca carrellista per magazzino di Brescia.\nRequisiti:\n"
          "- Patentino carrelli elevatori\n- Esperienza con SAP\n• Disponibilità ai turni\nPatente B richiesta")
    target = target_from_text(ad)
    assert target.title == "Carrellista"
    assert {"patentino carrelli elevatori", "sap", "turni", "patente b"} <= {k.lower() for k in target.keywords}
