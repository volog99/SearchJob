"""Tappa «Consensi» (decisione di Carlo, 08/12/2026): un consenso che va oltre la candidatura (terzi, partner,
marketing, newsletter, profilazione, comunicazioni commerciali) non si spunta mai da solo; obbligatorio → l'invio si
ferma con «altro» e decide il capo, facoltativo → resta vuoto. Il consenso al solo trattamento per la selezione resta
automatico. Solo dati finti, nessuna pagina vera."""

import uuid

import pytest
from sqlmodel import Session, select

from searchjob.applications.forms import consent, replay
from searchjob.applications.forms.fields import FormField, plan_fill
from searchjob.applications.forms.recipe import FieldRule, Locator, RecipeStep
from searchjob.models import User
from searchjob.profiles import Missing, Resolved
from searchjob.profiles.models import Profile

BEYOND = [
    # terzi
    "Acconsento alla comunicazione dei miei dati a società terze",
    "I consent to my personal data being shared with third parties",
    # partner
    "Acconsento alla condivisione dei miei dati con i partner del gruppo",
    "I agree that my data may be shared with partner companies",
    # marketing
    "Acconsento al trattamento dei dati per finalità di marketing",
    "I consent to the processing of my data for marketing purposes",
    # newsletter
    "Desidero iscrivermi alla newsletter",
    "Subscribe me to the newsletter",
    # profilazione
    "Acconsento alla profilazione delle mie preferenze",
    "I consent to profiling based on my data",
    # comunicazioni commerciali
    "Acconsento a ricevere comunicazioni commerciali",
    "I agree to receive commercial communications by email",
    # mista: candidatura + terzi
    "Acconsento al trattamento dei dati per la selezione e alla loro cessione a terzi",
    "I consent to the processing of my data for this application and to its disclosure to third parties",
    # altre selezioni (scelta prudente: oltre questa candidatura)
    "Acconsento alla conservazione del CV per future selezioni",
    "Please keep my CV for future job opportunities",
    # una negazione e un consenso nella stessa frase: conta il consenso
    "I dati non saranno ceduti a terzi e acconsento all'invio di materiale di marketing",
    "I agree that my data may be shared with partner companies even if I am not selected",
    # «non solo» non nega
    "I dati saranno comunicati non solo all'azienda, anche alle società partner",
    "I dati verranno non soltanto comunicati all'azienda, anche ai partner",
    "Your data will be not just shared with the employer, also with partner companies",
    "Your data will be not merely shared with the employer, also with partner companies",
    # la negazione vale solo per il verbo di cessione che la segue, non per tutta la frase («ne» è un pronome)
    "Privacy: il CV sarà condiviso con le società del gruppo anche se non selezionato",
    "Privacy: i dati saranno comunicati ai partner, che ne faranno uso per marketing",
    "We do not share your data except with our partners",
    "I dati non saranno comunicati a nessuno, salvo alle società partner",
    "I dati saranno condivisi con i partner e non saranno venduti",  # lo scopo prima della negazione resta
    "Acconsento che i miei dati, se non usati per la selezione, siano comunicati a terzi",  # con il consenso: tutta
    # si toglie solo l'inciso negato, fino alla virgola o al «e» che apre un'altra frase
    "Privacy: i tuoi dati non saranno venduti e saranno comunicati alle aziende partner",
    "We do not sell your data and we share it with our partners",
    "I tuoi dati non saranno venduti, ma comunicati alle società partner",
    "I tuoi dati non saranno venduti, verranno comunicati alle società partner",
    # altri destinatari
    "Acconsento alla comunicazione dei dati alle società controllate e collegate",
    "Acconsento alla comunicazione dei dati alle società consociate",
    "I agree to share my data with our subsidiaries",
    "Acconsento alla trasmissione del CV ad agenzie per il lavoro",
    "I consent to my CV being forwarded to recruitment agencies",
    "Make my CV visible to prospective employers and recruiters",
    "I agree to share my profile with potential employers",
    "Rendi il mio CV visibile alle aziende",
    # altri fini commerciali
    "Acconsento al trattamento per fini commerciali",
    "Acconsento all'uso dei dati per usi commerciali",
    "I agree to the commercial use of my data",
    "Acconsento al trattamento dei dati per attività commerciali",
    # l'aggettivo dopo il nome
    "Acconsento alla conservazione del CV per selezioni future",
    "Tienimi in considerazione per posizioni future",
    "Desidero ricevere offerte future",
    "Desidero ricevere offerte successive",
    "Avvisami delle nuove offerte",
]

ONLY_APPLICATION = [
    "Acconsento al trattamento dei dati personali per finalità di selezione del personale",
    "I consent to the processing of my personal data for recruitment purposes",
    "Ho letto e accetto l'informativa privacy ai sensi dell'art. 13 del Regolamento (UE) 2016/679 (GDPR)",
    # falsi positivi tipici delle informative: la frase che nega la cessione non è una richiesta
    "Acconsento al trattamento dei dati per la gestione della candidatura; i dati non saranno comunicati a terzi "
    "né utilizzati per finalità di marketing",
    "I have read the privacy notice and consent to the processing of my data for recruitment. "
    "Your data will not be shared with third parties or used for marketing.",
    "I accept the privacy policy. We never sell your data to third parties.",
    "I miei dati non verranno in alcun modo diffusi a terzi senza il mio consenso",
    "Acconsento al trattamento per la selezione. I dati non saranno venduti e ceduti a terzi",  # lista negata
    "I accept the privacy policy. We will not sell or share your data with third parties",
    "I accept the privacy policy. We will not sell and share your data with third parties",
    "Acconsento al trattamento dei dati del mio profilo per la candidatura",  # «profilo» non è profilazione
    "Acconsento al trattamento dei dati per la candidatura a Commerciale Estero",  # il ruolo non è un fine commerciale
    "Ho letto l'informativa privacy di Gruppo Finto S.p.A.",
    # falsi positivi delle parole nuove
    "I agree that the employer may process my data for this application",
    "I consent to the processing of my data by the recruiters of this company",
    "Acconsento al trattamento dei dati per questa selezione e per le fasi successive",
    "Acconsento al trattamento dei dati per la posizione di Addetto alle vendite",
]


@pytest.mark.parametrize("label", BEYOND)
def test_a_consent_beyond_the_application_is_recognised(label: str) -> None:
    assert consent.beyond_application("checkbox", label)


@pytest.mark.parametrize("label", ONLY_APPLICATION)
def test_the_consent_for_the_application_alone_is_not_flagged(label: str) -> None:
    assert not consent.beyond_application("checkbox", label)


def test_the_text_can_be_in_the_options_or_near_the_field() -> None:
    assert consent.beyond_application("radio", "Privacy", ["Acconsento alla cessione dei dati a terzi",
                                                           "Non acconsento"])
    assert consent.beyond_application("radio", "Comunicazioni commerciali", ["Acconsento", "Non acconsento"])
    assert consent.beyond_application("select", "Do you want to receive our newsletter?", ["Yes", "No"])
    assert consent.beyond_application("checkbox", "Accetto",
                                      near="Autorizzo la comunicazione dei miei dati a società partner")
    assert consent.beyond_application("checkbox", "I agree", near="Marketing emails from our partners")
    # la richiesta è ambigua («Consenso *») e la cessione sta nel paragrafo sopra: ci si ferma
    assert consent.beyond_application("checkbox", "Consenso *", near="Cessione dei dati a società terze. Consenso *")


ARTICLE_13 = ("Informativa ai sensi dell'art. 13 del GDPR: i dati saranno trattati per la selezione e potranno essere "
              "comunicati a società del gruppo e a partner tecnologici che gestiscono il servizio. "
              "Ho letto e accetto l'informativa privacy")


def test_the_notice_near_the_box_is_not_a_request() -> None:
    """L'informativa vicina elenca i destinatari, ma la casella chiede solo di averla letta: nel testo vicino conta
    uno scopo solo se la sua frase chiede un consenso, o se la casella da sola non dice a cosa (vedi sopra)."""
    assert not consent.beyond_application("checkbox", "Ho letto e accetto l'informativa privacy", near=ARTICLE_13)
    assert consent.beyond_application("checkbox", "Ho letto e accetto l'informativa privacy",
                                      near=ARTICLE_13 + ". Acconsento inoltre alla comunicazione dei dati ai partner")
    assert not consent.beyond_application("radio", "Privacy", ["Accetto", "Non accetto"], near=ARTICLE_13)
    # soli destinatari, e il fine nominato è negato: resta informativa
    assert not consent.beyond_application("checkbox", "Ho letto e accetto l'informativa privacy",
                                          near="I dati potranno essere comunicati a società del gruppo e non saranno "
                                               "usati per finalità di marketing")
    # la cessione negata resta informativa
    for notice in ("I dati non saranno ceduti a terzi", "I dati potranno essere comunicati a società del gruppo, "
                   "non saranno ceduti a terzi", "Your data will never be sold to third parties"):
        assert not consent.beyond_application("checkbox", "Ho letto e accetto l'informativa privacy", near=notice), notice
    # informativa con una parola di consenso: non è sicuramente informativa, conta
    assert consent.beyond_application("checkbox", "Ho letto e accetto l'informativa privacy",
                                      near="Previo consenso, i dati potranno essere comunicati ai partner")
    # la casella non dice a cosa acconsente: conta anche l'informativa (nel dubbio ci si ferma)
    assert consent.beyond_application("checkbox", "Consenso *", near=ARTICLE_13)


def test_a_choice_question_without_consent_words_is_not_a_consent() -> None:
    """Falsi positivi: domande di selezione e menu con le stesse parole, senza nessuna parola di consenso."""
    assert not consent.beyond_application("radio", "Hai esperienza nel marketing?", ["Sì", "No"])
    assert not consent.beyond_application("radio", "Hai lavorato per un'azienda conto terzi?", ["Sì", "No"])
    assert not consent.beyond_application("select", "Come hai saputo di noi?", ["LinkedIn", "Newsletter",
                                                                                "Sito partner"])
    assert not consent.beyond_application("radio", "Hai esperienza nella vendita?", ["Sì", "No"])
    assert not consent.beyond_application("text", "Acconsento al marketing")  # un campo di testo non è una spunta


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="Lucia Verdi",  # type: ignore[union-attr]
                sheet={"basics": {"name": "Lucia Verdi", "email": "lucia.finta@example.com"}})
    db.add(p)
    db.commit()
    return p


def _f(label: str, kind: str = "checkbox", required: bool = True, options: list[str] | None = None, *,
       ref: str = "e1", near: str = "", checked: bool = False) -> FormField:
    return FormField(ref=ref, role="checkbox", label=label, required=required, options=options or [], kind=kind,
                     near=near, checked=checked)


def test_plan_stops_on_a_required_consent_beyond_the_application(db: Session, profile: Profile) -> None:
    fields = [_f("Acconsento al trattamento dei dati per la selezione", ref="e1"),
              _f("Acconsento alla cessione dei dati a terzi", ref="e2"),
              _f("I agree to receive marketing emails", ref="e3", required=False)]
    plan = plan_fill(db, profile, fields)
    assert plan.values == {"e1": "true"}  # il consenso alla sola selezione resta automatico
    assert len(plan.consents) == 1 and "Acconsento alla cessione dei dati a terzi" in plan.consents[0]
    assert "decidi tu" in plan.consents[0] and plan.human == []  # il facoltativo resta vuoto, senza fermate


def test_plan_never_asks_an_answer_for_a_consent_beyond_the_application(db: Session, profile: Profile) -> None:
    """Un consenso non classificato come privacy (Sì/No) non arriva mai alla banca risposte o all'AI."""
    asked: list[str] = []

    def answer(question: str, kind: str) -> Resolved:  # noqa: ARG001
        asked.append(question)
        return Resolved("Sì", "banca", "risposta-1")

    fields = [_f("Vuoi ricevere comunicazioni commerciali?", "radio", True, ["Sì", "No"], ref="e1"),
              _f("Disponibilità a ricevere la newsletter", "radio", False, ["Sì", "No"], ref="e2"),
              _f("Disponibilità a iniziare", "text", True, ref="e3")]
    plan = plan_fill(db, profile, fields, answer)
    assert "e1" not in plan.values and "e2" not in plan.values and plan.values["e3"] == "Sì"
    assert asked == ["Disponibilità a iniziare"] and len(plan.consents) == 1


def test_plan_stops_on_a_consent_ticked_in_advance_by_the_site(db: Session, profile: Profile) -> None:
    plan = plan_fill(db, profile, [_f("Iscriviti alla newsletter", required=False, checked=True)])
    assert plan.values == {} and len(plan.consents) == 1 and "spuntato" in plan.consents[0]


def test_plan_reads_the_consent_text_near_the_box(db: Session, profile: Profile) -> None:
    plan = plan_fill(db, profile, [_f("Accetto", near="Acconsento al trattamento per finalità di profilazione")])
    assert plan.values == {} and len(plan.consents) == 1
    # un paragrafo o un titolo sopra «Ho letto e accetto» senza verbo di consenso: conta, la casella non si spunta
    # una frase informativa che nomina un fine (marketing, newsletter, profilazione) conta: è scartabile solo se
    # parla di soli destinatari
    for near in ("Consenso al trattamento per finalità di marketing da parte delle società partner",
                 "Comunicazione a terzi",
                 "Ti potranno essere inviate comunicazioni promozionali e newsletter",
                 "I tuoi dati vengono condivisi con i partner per finalità di marketing",
                 "Your data may be shared with our partners for profiling and marketing purposes",
                 "I dati potranno essere ceduti a società terze per loro autonome finalità",
                 "I dati potranno essere ceduti",
                 "I dati potranno essere comunicati a terzi per finalità autonome",
                 "I dati potranno essere comunicati a terzi per le loro autonome finalità",
                 "Your data may be sold to third parties",
                 "Your data may be disclosed to third parties for their own purposes"):
        plan = plan_fill(db, profile, [_f("Ho letto e accetto", near=near)])
        assert plan.values == {} and len(plan.consents) == 1, near


def test_empty_profile_with_consents_does_not_break(db: Session) -> None:
    owner = db.exec(select(User)).first()
    empty = Profile(owner_id=owner.id, name=f"Vuoto {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(empty)
    db.commit()
    plan = plan_fill(db, empty, [_f("Acconsento al trattamento per la selezione", ref="e1"),
                                 _f("Acconsento al marketing", ref="e2", required=False)])
    assert plan.values == {"e1": "true"} and plan.consents == []


# Riesecuzione: stessa regola, anche per una ricetta salvata prima (canonical «privacy_consenso» dal mappatore)


def _rule(name: str, *, canonical: str = "privacy_consenso", kind: str = "checkbox", required: bool = True,
          options: list[str] | None = None, key: str = "") -> FieldRule:
    return FieldRule(key=key, canonical=canonical, role="checkbox", name=name, kind=kind, required=required,
                     options=options or [], locators=[Locator(by="label", value=name)], mapped_by="llm")


def _step(*rules: FieldRule) -> RecipeStep:
    return RecipeStep(fields=list(rules), advance=Locator(by="role", value="button", name="Invia"), end_signal="",
                      fp_strict="x", fp_seq=[])


def _never(question: str, kind: str) -> Missing:
    raise AssertionError(f"domanda non attesa: {question} ({kind})")


class _Untouched:
    """La pagina non si tocca: la fermata o il salto arrivano prima di cercare il campo."""

    def __getattr__(self, name: str) -> object:
        raise AssertionError(f"pagina toccata: {name}")


def _fill(step: RecipeStep, refs: dict[str, str] | None = None, live: dict[str, FormField] | None = None,
          values: dict[str, Resolved] | None = None) -> tuple[object, list[object]]:
    filled: list[object] = []
    stop = replay._fill_step(_Untouched(), step, refs or {}, values or {}, {}, _never, filled,  # type: ignore[arg-type]
                             float("inf"), live or {})
    return stop, filled


def test_replay_stops_with_altro_on_a_required_consent_of_an_old_recipe() -> None:
    stop, filled = _fill(_step(_rule("Acconsento alla cessione dei miei dati a società partner")))
    assert stop is not None and stop.code == "altro" and "decidi tu" in stop.reason  # type: ignore[attr-defined]
    assert stop.unanswered is None and filled == []  # type: ignore[attr-defined]  # mai nella banca risposte


def test_replay_leaves_an_optional_consent_empty_even_with_a_saved_answer() -> None:
    rule = _rule("Vuoi ricevere la newsletter?", canonical="Vuoi ricevere la newsletter?", kind="radio",
                 required=False, options=["Sì", "No"])
    stop, filled = _fill(_step(rule), values={"Vuoi ricevere la newsletter?": Resolved("Sì", "banca", "r1")})
    assert stop is None and filled == []


def test_replay_reads_the_live_text_near_the_box_and_the_ticked_state() -> None:
    near = FormField(ref="e9", role="checkbox", label="Accetto", required=True, kind="checkbox",
                     near="Acconsento all'invio di comunicazioni commerciali")
    stop, _ = _fill(_step(_rule("Accetto", key="k1")), {"k1": "e9"}, {"e9": near})
    assert stop is not None and stop.code == "altro"  # type: ignore[attr-defined]
    preset = FormField(ref="e9", role="checkbox", label="Newsletter", kind="checkbox", checked=True)
    stop, _ = _fill(_step(_rule("Newsletter", key="k1", required=False)), {"k1": "e9"}, {"e9": preset})
    assert stop is not None and "spuntato" in stop.reason  # type: ignore[attr-defined]


def test_replay_keeps_the_consent_for_the_application_alone() -> None:
    rule = _rule("Acconsento al trattamento dei dati per la selezione del personale")
    assert not replay._beyond(rule, None)


def test_a_chosen_option_says_yes_only_when_it_assents() -> None:
    for yes in ("Sì", "Yes", "Acconsento", "I agree"):
        assert consent.assents(yes), yes
    for no in ("No", "Non acconsento", "I do not agree", "I don't consent", "Rifiuto", ""):
        assert not consent.assents(no), no


# Pagina finta con Chromium vero: il testo vicino e lo stato già spuntato vengono dallo snapshot

_PAGE = """<!doctype html><html><head><meta charset="utf-8"></head><body><form><div class=fields>
<label for=fn>Nome *</label><input id=fn name=nome required>
<label><input type=checkbox name=gdpr required> Accetto l'informativa privacy per la selezione</label>
<div class=box><p>Autorizzo la comunicazione dei miei dati alle società partner per finalità di marketing.</p>
<label><input type=checkbox name=mkt required> Accetto</label></div>
<p>Iscrizione alla mailing list del gruppo.</p><label><input type=checkbox name=nl> Sì, voglio</label>
<label><input type=checkbox name=news checked> Tienimi aggiornato con la newsletter</label>
<fieldset><legend>Comunicazioni commerciali</legend>
<label><input type=radio name=com value=si> Acconsento</label>
<label><input type=radio name=com value=no checked> Non acconsento</label></fieldset>
<label for=cm>Desideri ricevere offerte commerciali?</label>
<select id=cm name=cm><option>Seleziona</option><option selected>Sì</option><option>No</option></select>
<div><p>Autorizzo la cessione del CV ad agenzie per il lavoro.</p><label for=ag>Consenso</label>
<select id=ag name=ag><option>No</option><option>Sì</option></select></div></div>
<button type=submit>Invia candidatura</button></form></body></html>"""


@pytest.mark.browser
def test_the_snapshot_reads_the_text_near_the_box_and_the_ticked_state(browser: object) -> None:
    from searchjob.applications.forms.snapshot import read_fields

    page = browser.new_page()  # type: ignore[attr-defined]
    try:
        page.set_content(_PAGE)
        by_label = {f.label: f for f in read_fields(page).fields}
        assert "società partner" in by_label["Accetto"].near and not by_label["Accetto"].checked
        assert "partner" not in by_label["Accetto l'informativa privacy per la selezione"].near  # un altro campo
        assert "mailing list" in by_label["Sì, voglio"].near and not by_label["Sì, voglio"].checked  # testo sopra
        assert by_label["Tienimi aggiornato con la newsletter"].checked
        group = by_label["Comunicazioni commerciali"]
        assert not group.checked  # «Non acconsento» già scelto non è un sì
        page.check("input[name=com][value=si]")
        assert next(f for f in read_fields(page).fields if f.label == "Comunicazioni commerciali").checked
        assert by_label["Desideri ricevere offerte commerciali?"].checked  # menu con «Sì» già scelto
        assert "agenzie per il lavoro" in by_label["Consenso"].near and not by_label["Consenso"].checked
        page.set_content('<label for=nl>Iscrizione alla newsletter</label>'  # menu fatto a mano: conta il valore
                         '<input id=nl role=combobox aria-expanded=false value="Sì">')
        assert read_fields(page).fields[0].checked
    finally:
        page.close()


@pytest.mark.browser
def test_the_form_stops_with_altro_and_leaves_the_consents_alone(browser: object, db: Session,
                                                                  profile: Profile) -> None:
    from searchjob.applications.forms.agent import fill_form

    page = browser.new_page()  # type: ignore[attr-defined]
    try:
        page.set_content(_PAGE)
        result = fill_form(page, lambda fields: plan_fill(db, profile, fields), files={}, submit=False)
        assert result.status == "serve_intervento" and result.code == "altro"
        assert "«Accetto»" in (result.reason or "") and "spuntato" in (result.reason or "")
        assert "e altri 1" in (result.reason or "")  # il menu con «Sì» già scelto
        assert not page.is_checked("input[name=mkt]") and not page.is_checked("input[name=gdpr]")
        assert page.is_checked("input[name=com][value=no]")  # nulla toccato prima della decisione del capo
    finally:
        page.close()


_SHORT = """<!doctype html><html><head><meta charset="utf-8"></head><body><form>
<label for=fn>Nome *</label><input id=fn name=nome required>
<label><input type=checkbox name=news checked> Iscriviti alla newsletter</label>
<button type=submit>Invia candidatura</button></form></body></html>"""


@pytest.mark.browser
def test_replay_stops_on_a_box_ticked_by_the_site_outside_the_recipe(browser: object) -> None:
    """La prima ricetta salta i facoltativi non scritti (`first_recipe._step`) e l'impronta non vede lo stato spuntato:
    una newsletter già spuntata dal sito non è nella ricetta, ma la riesecuzione la vede e si ferma."""
    from searchjob.applications.forms import locators
    from searchjob.applications.forms.drift import Element, elements, entry, fingerprint
    from searchjob.applications.forms.snapshot import read_fields

    page = browser.new_page()  # type: ignore[attr-defined]
    try:
        page.set_content(_SHORT)
        snap = read_fields(page)
        name = next(f for f in snap.fields if f.label == "Nome *")
        fp_strict, fp_seq = fingerprint(elements(snap))
        step = RecipeStep(fields=[FieldRule(key=entry(Element(name.role, name.label, name.kind, name.required)),
                                            canonical="nome", role=name.role, name=name.label, kind=name.kind,
                                            required=True, locators=locators.locators_for(page, name),
                                            mapped_by="regole")],
                          advance=Locator(by="role", value="button", name="Invia candidatura"), end_signal="",
                          fp_strict=fp_strict, fp_seq=fp_seq)
        asked: list[object] = []

        class _Recipe:
            ats, tenant, version, steps = "sito", "127.0.0.1", 1, [step.model_dump()]

        result = replay.replay(page, _Recipe(), {"nome": Resolved("Lucia", "profilo", "profilo.nome")}, {},
                               before_submit=lambda filled: asked.append(filled), answer=_never)
        assert not result.submitted and result.code == "altro" and "spuntato" in (result.reason or "")
        assert asked == [] and page.is_checked("input[name=news]")
    finally:
        page.close()
