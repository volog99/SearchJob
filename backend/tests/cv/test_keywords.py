from searchjob.cv.keywords import added_keywords, allowed_keywords, style_report
from searchjob.profiles.sheet import Sheet

SHEET = Sheet.model_validate({
    "work": [{"name": "Ditta Finta", "position": "Magazziniere", "highlights": ["Gestione carrelli elevatori"]}],
    "skills": [{"name": "Excel"}, {"name": "HACCP"}, {"name": "Inventario", "keywords": ["picking", "SAP"]},
               {"name": "Muletto"}, {"name": "Spedizioni"}, {"name": "Lavoro di squadra"}],
    "certificates": [{"name": "Patentino carrello elevatore"}],
})
POSTING = ("Cercasi magazziniere con uso di SAP ed Excel, conoscenza HACCP, patentino del carrello elevatore, "
           "esperienza di picking e inventari, gestione delle spedizioni e dei muletti. Richiesta Python e AutoCAD.")


def test_only_profile_terms_and_cap() -> None:
    found = allowed_keywords(POSTING, SHEET)
    assert len(found) == 5
    assert "Python" not in found and "AutoCAD" not in found  # nel profilo non ci sono: rifiutate
    assert found[:3] == ["Magazziniere", "SAP", "Excel"]  # nell'ordine dell'annuncio


def test_lemmas_match_plural_and_protected_words_kept() -> None:
    found = allowed_keywords(POSTING, SHEET, limit=20)
    assert "Inventario" in found  # «inventari» nell'annuncio
    assert "Muletto" in found  # «muletti»
    assert "Lavoro di squadra" not in found  # assente dall'annuncio


def test_empty_inputs() -> None:
    assert allowed_keywords("", SHEET) == []
    assert allowed_keywords(POSTING, Sheet()) == []
    assert allowed_keywords(POSTING, SHEET, limit=None) == allowed_keywords(POSTING, SHEET)  # vuoto = 5


def test_added_keywords() -> None:
    base = "Magazziniere con esperienza di inventario."
    tailored = "Magazziniere esperto di SAP e inventario, uso di Excel."
    assert added_keywords(base, tailored, ["Magazziniere", "SAP", "Excel", "HACCP"]) == ["SAP", "Excel"]


BASE = ("Ho lavorato per cinque anni in un magazzino della logistica. Mi occupavo del carico e dello scarico delle "
        "merci. Ho usato il carrello elevatore ogni giorno. Ho tenuto in ordine l'inventario mensile.")


def test_style_close_to_base_no_warning() -> None:
    tailored = BASE.replace("Ho usato il carrello elevatore ogni giorno.", "Ho usato ogni giorno il carrello elevatore.")
    report = style_report(BASE, tailored)
    assert not report.warn and report.rewritten_pct <= 30


def test_style_far_from_base_warns() -> None:
    tailored = ("Professionista dinamico, proattivo, orientato al risultato, con eccellenti capacità relazionali e "
                "comunicative maturate in contesti dinamici, sfidanti e altamente competitivi della logistica integrata "
                "moderna, dinamico e proattivo in ogni sfida, sempre dinamico.")
    report = style_report(BASE, tailored)
    assert report.warn
    assert report.rewritten_pct == 100 and report.avg_sentence_delta > 50
    assert "dinamico" in report.repeated
    assert report.gulpease_base > report.gulpease_tailored


def test_style_thresholds_from_settings_and_empty() -> None:
    tailored = BASE + " Conosco bene la logistica."
    assert style_report(BASE, tailored, max_rewritten=10).warn  # soglia più severa
    assert not style_report("", "").warn


def test_tailor_passes_cap_and_reports_added_keywords(db, monkeypatch) -> None:  # noqa: ANN001
    import json
    import uuid

    from sqlmodel import select

    from searchjob.ai import runner
    from searchjob.ai.models import ProviderConnection
    from searchjob.cv.tailor import tailor_cv
    from searchjob.models import User
    from searchjob.profiles.models import Profile
    from tests.fakes.fake_provider import FakeProvider

    owner = db.exec(select(User)).first()
    sheet = {**SHEET.model_dump(mode="json"), "basics": {"summary": "Magazziniere con esperienza."}}
    profile = Profile(owner_id=owner.id, name=f"Kw {uuid.uuid4().hex[:12]}", sheet=sheet)
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    answer = {"label": "Magazziniere", "summary": "Magazziniere con esperienza in SAP ed Excel.",
              "skills_order": ["SAP", "Excel"], "highlights": {}}
    fake = FakeProvider([json.dumps(answer)])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    result = tailor_cv(db, profile, POSTING)
    sent = json.loads(fake.calls[0]["messages"][-1]["content"])
    assert len(sent["parole_chiave_ammesse"]) == 5
    assert result.report["parole_chiave"] == ["SAP", "Excel"]
    assert set(result.report["stile"]) >= {"rewritten_pct", "warn"}


def test_multiword_term_needs_all_words() -> None:
    sheet = Sheet.model_validate({"skills": [{"name": "Saldatura a filo"}, {"name": "Saldatura TIG"}]})
    assert allowed_keywords("Cercasi addetto alla saldatura TIG", sheet) == ["Saldatura TIG"]
