"""Candidatura via form come task in background: prepara CV e lettera, compila con Playwright, salva gli
screenshot cifrati. I portali (LinkedIn, Indeed) restano sempre a invio manuale in questa fase."""

import json
import logging
import shutil
import tempfile
import uuid
from collections.abc import Callable, Sequence
from contextlib import nullcontext
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from sqlmodel import Session, col, select

from searchjob import jobs
from searchjob.ai.runner import AllModelsFailed, automatic
from searchjob.applications import claims, gate, sent_outcome
from searchjob.applications import preview as preview_mod
from searchjob.applications.forms import first_recipe, network, relearn
from searchjob.applications.forms import recipe as recipes
from searchjob.applications.forms.agent import FormResult, fill_form
from searchjob.applications.forms.fields import (
    FillPlan,
    FormField,
    plan_fill,
    profile_answers,
)
from searchjob.applications.forms.models import FormRecipe
from searchjob.applications.forms.outcome import Evidence
from searchjob.applications.forms.replay import (
    CLICK_UNSURE,
    AnswerFn,
    OnAdvance,
    ReplayResult,
    replay,
)
from searchjob.applications.forms.snapshot import Snapshot
from searchjob.applications.gate import BeforeSubmit
from searchjob.applications.letter import Letter, cited_of, open_answer, write_letter
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.snapshot import freeze
from searchjob.applications.stops import Block, StopCode, sender, stop
from searchjob.catalog.portals import portal_for_host
from searchjob.core import tasks
from searchjob.core.browser import in_use_scope, launch_chromium, new_page
from searchjob.core.db import engine
from searchjob.core.errors import friendly
from searchjob.core.files import read_file, save_file
from searchjob.core.vault import VaultLocked
from searchjob.cv import FidelityError
from searchjob.cv.privacy_clause import needs_clause
from searchjob.cv.render import generate_cv, html_to_pdf, render_letter_html
from searchjob.cv.service import style_for
from searchjob.cv.tailor import tailor_cv
from searchjob.cv.translate import is_english, translate_sheet
from searchjob.documents.models import Document
from searchjob.insights.service import FORM_EXPERIMENTS, assign, param_for
from searchjob.jobs.models import Job, JobPosting
from searchjob.jobs.webpolicy import (
    ForbiddenRedirect,
    closed_portal_message,
    guard_requests,
    host,
    never_read,
)
from searchjob.notifications.service import notify
from searchjob.profiles import Missing, Resolved, Sheet, resolve
from searchjob.profiles.answers import add_pending_question
from searchjob.profiles.contacts import effective_contacts
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings

PAGE_TIMEOUT_MS = 30_000
logger = logging.getLogger(__name__)


def portal_of(url: str | None) -> str | None:
    return portal_for_host(host(url or ""))


def _event(session: Session, app: Application, kind: str, detail: str | None = None,
           screenshot: str | None = None) -> None:
    session.add(ApplicationEvent(application_id=app.id, kind=kind, detail=detail, screenshot=screenshot))


def _set(session: Session, app: Application, status: str, reason: str | None) -> Application:
    """Gli stati che non sono fermate (`in_compilazione`, `inviata`, `pronta`, anteprima); le fermate passano da
    `stops.stop`, con il codice per «Andamento»."""
    app.status, app.reason, app.updated_at = status, reason, datetime.now(UTC)
    if status == "inviata":
        app.sent_at = app.updated_at
    _event(session, app, status, reason)
    if status == "pronta":
        notify(session, app.profile_id, status, "Modulo pronto da confermare", reason,
               link=f"/candidature?app={app.id}")
    session.add(app)
    session.commit()
    session.refresh(app)
    return app


def _blocked(url: str) -> str | None:
    if message := closed_portal_message(url):
        return message
    if portal_of(url):
        return ("Candidatura su un portale (LinkedIn, Indeed): invia dal portale, SearchJob non lo "
                "automatizza. Apri il link dell'annuncio")
    if not url or never_read(url):
        return "Indirizzo del modulo non utilizzabile: candidati dal link"
    return None


def start_form_application(session: Session, app: Application, job: Job, *, submit: bool,
                           url: str | None = None, auto: bool = False) -> Application:
    """Controlli prima del browser, poi il task `application.form`.

    `url`: la pagina del modulo mostrata nell'anteprima («Conferma»): si apre quella, anche se nel frattempo
    l'annuncio è stato riletto con un indirizzo diverso. `auto`: invio di «Da solo» (per `gate.final`)."""
    posting = JobPosting.model_validate(job.data)
    url = url or posting.apply_url or job.url or ""
    app.channel = "form"
    if reason := _blocked(url):
        return stop(session, app, "portale_bloccato", reason)
    app = _set(session, app, "in_compilazione", None)
    tasks.submit("application.form", {"application_id": str(app.id), "submit": submit, "url": url, "auto": auto})
    return app


def form_preview(session: Session, profile: Any, app: Application, job: Job) -> Application:
    """Modulo in «manuale»: CV e lettera preparati e conservati (cifrati), anteprima salvata, nessun browser.

    «Conferma» (`applications.send`) avvia poi il modulo con proprio questi file (`_approved_files`)."""
    posting = JobPosting.model_validate(job.data)
    url = posting.apply_url or job.url or ""
    app.channel = "form"
    if reason := _blocked(url):  # prima dell'AI: niente token per un modulo che non si potrà inviare
        return stop(session, app, "portale_bloccato", reason)
    try:
        files, letter = prepare_form_material(session, profile, job)
    except VaultLocked:
        return stop(session, app, "cassaforte", "Sblocca la cassaforte per preparare CV e lettera")
    except FidelityError:
        return stop(session, app, "fedelta", "CV o lettera non hanno superato la verifica di fedeltà")
    except AllModelsFailed as exc:
        return stop(session, app, "ai_non_disponibile", f"AI non disponibile: {str(exc)[:200]}")
    try:
        _keep_approved(session, app, files)
    finally:
        for folder in {Path(f).parent for f in files.values()}:  # CV e lettera in chiaro: mai lasciati sul disco
            shutil.rmtree(folder, ignore_errors=True)
    preview_mod.save(session, app, channel="form", recipient=url, subject=None, body="\n\n".join(letter),
                     attachments=[Path(f).name for f in files.values()], kinds=list(files), cited=cited_of(letter))
    return _set(session, app, preview_mod.KIND, None)


def _keep_approved(session: Session, app: Application, files: dict[str, str]) -> None:
    """In approvazione si conservano (cifrati) CV e lettera mostrati: alla conferma si invia proprio quelli."""
    stored = {key: [save_file(f"forms/{app.id}/{key}-{Path(path).name}", Path(path).read_bytes(), encrypted=True),
                    Path(path).name] for key, path in files.items()}
    _event(session, app, "file_approvati", json.dumps(stored, ensure_ascii=False))


def _approved_event(session: Session, app: Application) -> ApplicationEvent | None:
    return session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id,
                                                       ApplicationEvent.kind == "file_approvati")
                        .order_by(col(ApplicationEvent.created_at).desc())).first()


def replace_letter(session: Session, profile: Any, app: Application, posting: JobPosting,
                   paragraphs: list[str]) -> None:
    """La lettera rifatta dopo il Selezionatore (spec dell'invio §4.7) prende il posto di quella approvata: stesso
    CV, PDF nuovo (cifrato). Se il modulo non allega la lettera basta l'anteprima."""
    event = _approved_event(session, app)
    stored = json.loads(event.detail) if event is not None and event.detail else {}
    if "lettera" not in stored:
        return
    pdf = html_to_pdf(render_letter_html(Sheet.model_validate(profile.sheet or {}), effective_contacts(profile),
                                         paragraphs, posting.company))
    name = stored["lettera"][1]
    stored["lettera"] = [save_file(f"forms/{app.id}/lettera-{uuid.uuid4().hex[:8]}-{name}", pdf, encrypted=True),
                         name]
    _event(session, app, "file_approvati", json.dumps(stored, ensure_ascii=False))
    session.commit()


def _approved_files(session: Session, app: Application) -> dict[str, str] | None:
    event = _approved_event(session, app)
    if event is None or not event.detail:
        return None
    folder = Path(tempfile.mkdtemp(prefix="searchjob-form-"))
    out = {}
    for key, (stored, name) in json.loads(event.detail).items():
        (folder / name).write_bytes(read_file(stored))
        out[key] = str(folder / name)
    return out


def prepare_files(session: Session, profile: Any, job: Job) -> dict[str, str]:
    """CV adattato e lettera in PDF in una cartella temporanea (le verifiche di fedeltà restano attive)."""
    return prepare_form_material(session, profile, job)[0]


def prepare_form_material(session: Session, profile: Any, job: Job) -> tuple[dict[str, str], list[str]]:
    """I file di `prepare_files` e i paragrafi della lettera (per l'anteprima)."""
    posting = JobPosting.model_validate(job.data)
    ad_text = posting.description or job.raw_text or ""
    params = _variants(session, profile, job)  # A/B anche nel ramo modulo (spec dell'invio §7)
    tailored = tailor_cv(session, profile, ad_text, variante=params.get("cv_sommario"))
    lang = "en" if is_english(ad_text) else "it"  # annuncio in inglese → CV in inglese, verificato
    cv_sheet = translate_sheet(session, profile, tailored.sheet) if lang == "en" else tailored.sheet
    cv = generate_cv(session, profile, style_for(params.get("cv_colonne")), lang, sheet=cv_sheet, job_id=job.id,
                         report=tailored.report, privacy=needs_clause(ad_text, get_settings(session).privacy_clause))
    cv_doc = session.get(Document, cv.pdf_document_id)
    assert cv_doc is not None
    letter = write_letter(session, profile, posting, variante=params.get("lettera"))  # può fallire (fedeltà, AI): prima di scrivere su disco
    content = {"cv": read_file(cv_doc.storage_path),
               "lettera": html_to_pdf(render_letter_html(tailored.sheet, effective_contacts(profile), letter, posting.company))}
    folder = Path(tempfile.mkdtemp(prefix="searchjob-form-"))
    paths = {"cv": folder / (cv_doc.archive_name or "CV.pdf"), "lettera": folder / "Lettera.pdf"}
    try:
        for key, path in paths.items():
            path.write_bytes(content[key])
    except OSError:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return {k: str(v) for k, v in paths.items()}, letter


def _variants(session: Session, profile: Any, job: Job) -> dict[str, str | None]:
    """I parametri degli esperimenti per questa candidatura; la variante si assegna una volta sola."""
    app = session.exec(select(Application).where(Application.profile_id == profile.id,
                                                 Application.job_id == job.id)).first()
    variant = assign(session, app, only=FORM_EXPERIMENTS) if app is not None else None
    return {key: param_for(session, variant, key) for key in FORM_EXPERIMENTS}


def _shown_letter(session: Session, app: Application) -> Letter | None:
    """La lettera del modulo salvata nell'anteprima, con le voci citate dal Copywriter: la stessa che il cancello
    finale usa per verificare una risposta aperta (`final_check._from_saved_letter`)."""
    shown = preview_mod.latest(session, app)
    if shown is None or shown.channel != "form" or not shown.cited or not shown.body.strip():
        return None
    letter = Letter(shown.body.split("\n\n"))
    letter.cited = shown.cited
    return letter


def _answerer(session: Session, profile: Any, app: Application, *, auto: bool) -> AnswerFn:
    """Le risposte del modulo (§4.5): `resolve` (profilo, banca esatta, alias; la somiglianza solo nel clic del capo),
    poi per una domanda aperta di motivazione 2–3 frasi dalla lettera dell'anteprima che superano la fedeltà
    (`open_answer`). Una domanda si risolve una volta per corsa: il Copywriter non si richiama a ogni passo.

    La risposta dalla lettera solo in «Da solo» (`auto`): un invio confermato dal capo manda solo ciò che il capo ha
    visto nell'anteprima (CV e lettera), e una risposta scritta dopo la conferma non l'ha vista; la domanda resta a
    lui, in coda nella banca risposte."""
    seen: dict[tuple[str, str], Resolved | Missing] = {}

    def answer(question: str, kind: str) -> Resolved | Missing:
        if (question, kind) not in seen:
            found = resolve(session, profile, question, kind, auto=auto)
            if auto and isinstance(found, Missing) and kind == "aperta" and (letter := _shown_letter(session, app)):
                try:
                    with automatic():  # in «Da solo» conta nel tetto automatico
                        found = open_answer(session, profile, question, letter)
                except AllModelsFailed:
                    found = Missing(question=question)  # AI giù: la domanda passa al capo
            seen[question, kind] = found
        return seen[question, kind]
    return answer


def _builder(session: Session, profile: Any, answer: AnswerFn | None = None) -> Any:
    def build(fields: list[FormField]) -> FillPlan:
        plan = plan_fill(session, profile, fields, answer)
        for f in plan.open:  # domanda nuova: in coda nella banca risposte, mai inventata
            add_pending_question(session, profile.id, f.label)
        return plan
    return build


MAX_REDIRECTS = 5


def open_and_fill(page: Any, url: str, plan_builder: Callable[[list[FormField]], FillPlan], *,
                  files: dict[str, str], submit: bool, before_submit: BeforeSubmit | None = None,
                  before_advance: BeforeSubmit | None = None, seen: list[relearn.Seen | None] | None = None,
                  known: Sequence[str] = ()) -> FormResult:
    """Apre il modulo e lo compila. In `seen` la struttura di ogni passo prima di compilarlo, senza i valori `known`
    (None per un passo che non si lascia leggere): da una corsa riuscita nasce la prima ricetta (`first_recipe`)."""
    follow = _open(page, url)

    def look(snap: Snapshot) -> None:
        if seen is None:
            return
        try:
            seen.append(relearn.capture(page, snap, known))
        except Exception:  # noqa: BLE001 - la struttura serve solo alla ricetta: la compilazione va avanti
            seen.append(None)

    return fill_form(page, plan_builder, files=files, submit=submit, before_submit=before_submit, after_click=follow,
                     before_advance=before_advance, on_step=look)


def open_and_replay(page: Any, url: str, row: FormRecipe, values: dict[str, Resolved], files: dict[str, str], *,
                    before_submit: BeforeSubmit, before_advance: BeforeSubmit, answer: AnswerFn,
                    on_advance: OnAdvance, log: network.RequestLog,
                    seen: dict[int, relearn.Seen] | None = None) -> ReplayResult:
    """Apre il modulo e lo riesegue dalla ricetta, annotando le scritture di ogni fase nel registro `log` e in `seen`
    la struttura di ogni passo prima di compilarlo."""
    log.attach(page)  # prima di aprire: si vede ogni richiesta
    follow = _open(page, url)
    final = len(row.steps) - 1

    def advance(index: int, commits: bool) -> None:
        log.mark(index, page.url)
        on_advance(index, commits)

    def submit_ok(filled: list[gate.Filled]) -> Block | None:
        if (block := before_submit(filled)) is None:
            log.mark(final, page.url)  # dopo il sì del cancello, subito prima del clic finale
        return block

    def look(index: int, snap: Snapshot) -> None:
        if seen is not None:
            seen[index] = relearn.capture(page, snap, [r.text for r in values.values()])

    return replay(page, row, values, files, before_submit=submit_ok, answer=answer, on_advance=advance,
                  after_click=follow, before_advance=before_advance, on_step=look)


def _open(page: Any, url: str) -> Callable[[], None]:
    """Apre il modulo; restituisce la funzione che segue i redirect dopo ogni clic. I redirect della pagina
    (all'apertura e dopo ogni clic, anche dopo l'invio) si seguono uno alla volta con `goto`: ogni passo ripassa dal
    filtro del browser, che Playwright chiama solo per il primo indirizzo di una catena (errore J2-1), e la pagina
    finale ha il suo indirizzo."""
    hops: list[str] = []
    guard_requests(page, url, on_redirect=hops.append)

    def follow() -> None:
        for _hop in range(MAX_REDIRECTS):
            if not hops:
                return
            target = hops[-1]
            hops.clear()
            if never_read(target):
                raise ForbiddenRedirect("Il sito rimanda a un indirizzo che SearchJob non apre: candidati dal link")
            page.goto(target, timeout=PAGE_TIMEOUT_MS)
        if hops:
            raise ForbiddenRedirect("Il sito rimanda ad altre pagine troppe volte: candidati dal link")

    page.goto(url, timeout=PAGE_TIMEOUT_MS)
    follow()
    return follow


# segni che la candidatura può essere già registrata sul sito: da lì mai una ripetizione né un rinvio (§4.4)
STARTED = ("invio_in_corso", "percorso_avviato")
INTERRUPTED = ("SearchJob si è interrotto durante l'invio: verifica sul sito se la candidatura è arrivata prima di "
               "riprovare")
HALFWAY = "Un passo già superato può aver registrato la candidatura: verifica sul sito prima di riprovare"
CLICKED = "Il clic su «Invia» è partito: verifica sul sito o nella posta se la candidatura è arrivata"
NO_EVIDENCE = Evidence(page=False, request=False, email=None)  # nessun segnale raccolto: incerto


def _submit_started(session: Session, app: Application) -> bool:
    events = session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)
                          .order_by(col(ApplicationEvent.created_at))).all()
    started = [e.created_at for e in events if e.kind == "in_compilazione"]
    return any(e.kind in STARTED and (not started or e.created_at >= started[-1]) for e in events)


def _site(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")  # come `gate._host`, dove nasce il claim


def _recipe(session: Session, profile: Profile, url: str) -> FormRecipe | None:
    """La ricetta dell'azienda, se c'è e non è da reimparare (la ricetta di base dell'ATS la usa `relearn`).
    Una ricetta `nuova` con un campo del mappatore chiede prima la conferma del capo (§4.3, scelta 1C)."""
    key = recipes.recipe_key(url, jobs.detect_ats(url))
    row = recipes.current(session, profile.owner_id, *key) if key else None
    if row is None or row.status == "da_reimparare" or not row.steps:
        return None
    return None if recipes.pending_mapping(row) else row


def _email_before_send(session: Session, app: Application) -> bool:
    """Un'email di conferma dell'azienda è arrivata prima del clic finale (§4.3, segnale 2)."""
    events = session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)).all()
    sent = [e.created_at for e in events if e.kind == "invio_in_corso"]
    return bool(sent) and any(e.kind == "risposta_conferma" and e.created_at <= max(sent) for e in events)


def _learn(session: Session, app: Application, row: FormRecipe, log: network.RequestLog, known: list[str], *,
           confirmed: bool) -> None:
    if not confirmed:  # nel dubbio (anche «in attesa») la serie di corse confermate si interrompe: si resta prudenti
        recipes.record_uncertain(session, row.owner_id, row.id)
        return
    steps = recipes.steps_of(row)
    learned = log.submit_pattern(len(steps) - 1)
    quiet = network.quiet_steps(log, len(steps), steps[-1].submit_request or learned,
                                email_before_final=_email_before_send(session, app))
    recipes.record_confirmed(session, row.owner_id, row.id, quiet=quiet, submit_request=learned, known=known)


def _after_replay(session: Session, app: Application, row: FormRecipe, result: ReplayResult,
                  log: network.RequestLog, known: list[str]) -> Application:
    """Esito della riesecuzione: mai un'altra corsa dopo un passo che può aver registrato la candidatura."""
    if result.submitted and result.code is not None:  # sfida aperta dal clic: forse partita, decide il capo
        recipes.record_uncertain(session, row.owner_id, row.id)
        return _clicked_stop(session, app, result.code, result.reason)
    if result.submitted:
        app.attachments = sorted(f.canonical for f in result.filled if f.file)
        app = _set(session, app, "inviata", None)  # al clic: vale per tetto e ritmo (§4.6)
        _event(session, app, "ricetta", f"{row.ats} {row.tenant}".strip() + f", versione {row.version}")
        verdict = sent_outcome.record(session, app, result.evidence or NO_EVIDENCE)
        try:  # la candidatura è inviata: un errore sulla ricetta non la cambia mai
            _learn(session, app, row, log, known, confirmed=verdict == "confermata")
        except Exception:  # noqa: BLE001
            session.rollback()
            logger.exception("Ricetta del modulo non aggiornata dopo l'invio")
        return app
    reason = result.reason or "Invio fermato prima del clic"
    if result.unanswered:  # domanda nuova: in coda nella banca risposte, come in `_builder` (§4.5)
        add_pending_question(session, app.profile_id, result.unanswered)
    started = _submit_started(session, app)
    if result.code not in (None, "altro", "esito_incerto"):  # cancello, domanda, CAPTCHA, accesso: il capo decide
        return stop(session, app, result.code, f"{reason}. {HALFWAY}" if started else reason)
    if started:
        return stop(session, app, "esito_incerto", f"{reason}. {HALFWAY}")
    if result.code == "altro":  # campo, «Avanti» o segnale mancati, deriva: la riparazione non è bastata
        recipes.mark_relearn(session, row.owner_id, row.id)
    return stop(session, app, result.code or "altro", reason)


def _learn_first(session: Session, profile: Profile, url: str, seen: list[relearn.Seen | None], known: list[str],
                 filled: dict[str, str]) -> None:
    """Dopo un invio confermato dalla pagina, la prima ricetta del modulo (`nuova`, §4.3). Un errore qui non cambia mai
    la candidatura inviata. `known`: gli stessi valori di `replay`, per un'impronta che la corsa dopo ritrova."""
    key = recipes.recipe_key(url, jobs.detect_ats(url))
    if key is None or not seen:
        return
    try:
        extra = [*first_recipe.refusal_values(profile), *first_recipe.written_values(seen, filled)]
        first_recipe.save_first(session, profile.owner_id, *key, seen, known, extra, filled=filled)
    except Exception:  # noqa: BLE001
        session.rollback()
        logger.exception("Prima ricetta del modulo non salvata")


CHECK_MAPPING = "Ho reimparato il modulo: prima di usarlo da solo controlla i campi collegati dall'AI ({fields})"


def _relearn(session: Session, app: Application, profile: Profile, row: FormRecipe, result: ReplayResult,
             seen: dict[int, relearn.Seen], known: list[str]) -> tuple[FormRecipe | None, ReplayResult]:
    """Dopo un passo fallito: la versione nuova da rieseguire da capo, oppure il risultato col motivo per il capo.
    Solo prima del clic finale e mai se un passo può già aver registrato la candidatura (§5)."""
    if result.submitted or result.code != "altro" or _submit_started(session, app):
        return None, result
    adapted = relearn.adapt(session, profile, row, result.step - 1, seen, known)
    if adapted.row is None:
        return None, replace(result, reason=adapted.note) if adapted.note else result
    if pending := recipes.pending_mapping(adapted.row):
        names = ", ".join(f"«{name}» come {canonical}" for name, canonical in pending[:3])
        more = f" e altri {len(pending) - 3}" if len(pending) > 3 else ""
        return None, replace(result, reason=f"{result.reason}. {CHECK_MAPPING.format(fields=names + more)}")
    return adapted.row, result


def _clicked_stop(session: Session, app: Application, code: StopCode, reason: str | None) -> Application:
    """Clic su «Invia» fatto, poi una sfida o un errore: esito incerto, mai un secondo tentativo automatico."""
    app.outcome = "incerto"
    sent_outcome.mark_clicked(session, app)  # il clic è partito: conta nel tetto e nel ritmo
    return stop(session, app, code, f"{reason or CLICK_UNSURE}. {CLICKED}")


def _release_if_unsent(session: Session, app: Application) -> None:
    """Il modulo è finito senza invio e senza un passo che può aver registrato la candidatura: l'azienda torna
    libera (claim di «Da solo», §6.1). Un modulo rimandato per il ritmo resta «in_compilazione» e la tiene."""
    if app.status not in ("inviata", "in_compilazione") and not _submit_started(session, app):
        claims.release(session, app.id)


def run_form(session: Session, app: Application, submit: bool, url: str | None = None, *,
             auto: bool = False) -> Application:
    """`auto`: invio di «Da solo»; `gate.final` è più severo (spec dell'invio §6.1)."""
    app = _run_form(session, app, submit, url, auto=auto)
    _release_if_unsent(session, app)
    return app


def _run_form(session: Session, app: Application, submit: bool, url: str | None, *, auto: bool) -> Application:
    profile, job = session.get(Profile, app.profile_id), session.get(Job, app.job_id)
    if profile is None or job is None:
        return stop(session, app, "annuncio_sparito", "Annuncio o profilo non più disponibili")
    if _submit_started(session, app):
        return stop(session, app, "esito_incerto", INTERRUPTED)
    if auto and submit and sent_outcome.blocks_auto(app):  # prima del browser: mai un secondo tentativo da solo
        return stop(session, app, "esito_incerto", sent_outcome.BLOCKED)
    if auto and submit and not gate.auto_send_for(session, profile):  # spento dopo l'accodamento: niente browser
        return stop(session, app, "altro",
                    gate.NOT_OWNER if not gate.owner_is_admin(session, profile) else gate.SWITCHED_OFF)
    shown_url = url
    url = url or JobPosting.model_validate(job.data).apply_url or job.url or ""  # quella dell'anteprima, se c'è
    if auto and submit and (wait := claims.pace_wait(session, app.profile_id, _site(url),
                                                     gate.limits_for(session).per_site_gap_min, app_id=app.id)):
        # ritmo per sito (§6.3): prima di preparare e di aprire il browser, il task si rimanda. Il gettone del turno
        # (l'id dell'evento) fa valere solo il task nuovo: quello vecchio, rilanciato, non apre nulla
        turn = ApplicationEvent(application_id=app.id, kind="rimandata",
                                detail=f"Un altro invio allo stesso sito da poco: riprovo tra "
                                       f"{max(1, round(wait.total_seconds() / 60))} minuti")
        app.updated_at = datetime.now(UTC)
        session.add_all([turn, app])
        session.commit()
        tasks.submit("application.form", {"application_id": str(app.id), "submit": submit, "url": shown_url,
                                          "auto": auto, "turn": str(turn.id)}, delay=wait.total_seconds())
        return app
    row = _recipe(session, profile, url) if auto and submit and gate.auto_send_enabled(session) else None
    try:
        files = _approved_files(session, app) or prepare_files(session, profile, job)
    except VaultLocked:
        return stop(session, app, "cassaforte", "Sblocca la cassaforte per preparare CV e lettera")
    except FidelityError:
        return stop(session, app, "fedelta", "CV o lettera non hanno superato la verifica di fedeltà")
    except AllModelsFailed as exc:
        return stop(session, app, "ai_non_disponibile", f"AI non disponibile: {str(exc)[:200]}")

    approved: set[gate.Filled] = set()  # risposte libere già passate dal cancello in questa corsa

    def gated(filled: list[gate.Filled]) -> Block | None:
        """Il cancello sui campi scritti fin lì. A ogni passo i controlli sui campi del profilo; il Selezionatore (AI)
        rilegge tutte le risposte libere solo se ce n'è una nuova, altrimenti non le riceve (già approvate così)."""
        free = {f for f in filled if not f.file and f.source != "profilo"}
        asked = filled if free - approved else [f for f in filled if f not in free]
        with automatic() if auto else nullcontext():  # in «Da solo» la spesa AI conta nel tetto automatico
            block = gate.final(session, app, asked, auto=auto)
        if block is None:
            approved.update(free)
        return block

    sent_cv: bytes | None = None

    def before_submit(filled: list[gate.Filled]) -> Block | None:
        """Subito prima del clic: il cancello sui campi compilati (§6.1); se dice sì si traccia l'invio, così dopo
        un crash non si ricompila (niente doppio invio)."""
        block = gated(filled)
        if block is None:
            _event(session, app, "invio_in_corso")
            session.commit()
        return block

    def before_advance(filled: list[gate.Filled]) -> Block | None:
        """Prima di un «Avanti» che può registrare la candidatura: il cancello sui campi scritti fin lì, senza il
        segno `invio_in_corso` (nessun clic su «Invia»)."""
        return gated(filled)

    def agent_advance(filled: list[gate.Filled]) -> Block | None:
        """Prima di un «Avanti» di `fill_form`, che senza ricetta può sempre registrare la candidatura: il cancello e,
        se dice sì, il segno `percorso_avviato` prima del clic. Da lì mai un'altra corsa, neanche dopo un crash."""
        block = gated(filled)
        if block is None:
            _event(session, app, "percorso_avviato", "Passo senza ricetta")
            session.commit()
        return block

    def on_advance(index: int, commits: bool) -> None:
        """Prima del clic su un «Avanti» che può registrare la candidatura: da qui mai un'altra corsa (§4.4)."""
        if commits:
            _event(session, app, "percorso_avviato", f"Passo {index + 1}")
            session.commit()

    values = profile_answers(profile)
    known = [r.text for r in values.values()]
    answer = _answerer(session, profile, app, auto=auto)  # una per corsa: anche dopo la riesecuzione da capo
    result: FormResult | None = None
    replayed: ReplayResult | None = None
    first_seen: list[relearn.Seen | None] = []  # i passi della compilazione senza ricetta: la prima ricetta
    shots: list[bytes] = []
    try:
        from playwright.sync_api import (
            sync_playwright,  # dentro il try: senza Playwright i file si cancellano lo stesso
        )

        for first in (True, False):  # al massimo una riesecuzione da capo, dopo la riparazione
            log = network.RequestLog(url)
            seen: dict[int, relearn.Seen] = {}
            with sync_playwright() as p, in_use_scope():
                browser = launch_chromium(p)
                try:
                    page = new_page(browser)
                    page.set_default_timeout(PAGE_TIMEOUT_MS)
                    if row is not None:  # solo «Da solo» con l'interruttore acceso (§6.3)
                        replayed = open_and_replay(
                            page, url, row, values, files, before_submit=before_submit,
                            before_advance=before_advance, on_advance=on_advance, log=log, seen=seen,
                            answer=answer)
                        shots += replayed.screenshots
                    else:
                        result = open_and_fill(page, url, _builder(session, profile, answer), files=files,
                                               submit=submit,
                                               before_submit=before_submit, before_advance=agent_advance,
                                               seen=first_seen, known=[*known, *first_recipe.refusal_values(profile)])
                        shots += result.screenshots
                finally:
                    browser.close()  # sempre chiuso, anche dopo un errore
            if not first or row is None or replayed is None:
                break
            # a browser chiuso: il mappatore può usare il modello del PC
            newer, replayed = _relearn(session, app, profile, row, replayed, seen, known)
            if newer is None:
                break
            row = newer
        if result is not None and result.status == "pronta":
            _keep_approved(session, app, files)
        sent = replayed.submitted if replayed is not None else result is not None and result.status == "inviata"
        if sent and "cv" in files:
            sent_cv = Path(files["cv"]).read_bytes()  # il CV com'è partito (R10a): salvato cifrato più sotto
    finally:
        for folder in {Path(f).parent for f in files.values()}:  # CV e lettera in chiaro: mai lasciati sul disco
            shutil.rmtree(folder, ignore_errors=True)
    _keep_screenshots(session, app, shots)
    if (replayed is not None and replayed.submitted) or (result is not None and (result.clicked or
                                                                                 result.status == "inviata")):
        app.sent_by = sender(auto)  # chi ha fatto cliccare «Invia»: si salva con `sent_at` («Andamento»)
    if replayed is not None and row is not None:
        if replayed.submitted:
            _freeze(app, job, sent_cv)  # annuncio e CV com'erano all'invio (R10a), prima del commit di «inviata»
        return _after_replay(session, app, row, replayed, log, known)
    assert result is not None
    if result.clicked and result.status != "inviata":  # sfida aperta dal clic su «Invia»
        return _clicked_stop(session, app, result.code or "esito_incerto", result.reason)
    if result.status == "inviata":  # «inviata» = clic fatto; l'esito lo dà il verdetto, mai il solo testo (§4.6)
        app.attachments = sorted(v for v in result.filled.values() if v in ("cv", "lettera"))
        _freeze(app, job, sent_cv)  # annuncio e CV com'erano all'invio (R10a), prima del commit di «inviata»
        app = _set(session, app, "inviata", None)
        sent_outcome.record(session, app, result.evidence or NO_EVIDENCE)
        if result.evidence is not None and result.evidence.page:  # confermato dalla pagina (§4.6): la prima ricetta
            _learn_first(session, profile, url, first_seen, known, result.filled)
        return app
    if result.status == "pronta":
        return _set(session, app, "pronta", result.reason or "Modulo compilato: controlla e conferma l'invio")
    reason = result.reason or "Invio fermato prima del clic"
    if _submit_started(session, app):  # un «Avanti» superato può aver registrato la candidatura: decide il capo
        return stop(session, app, result.code or "esito_incerto", f"{reason}. {HALFWAY}")
    if result.code is not None:  # fermata dal cancello prima del clic, con il suo codice
        return stop(session, app, result.code, reason)
    return stop(session, app, "errore", reason)


def _keep_screenshots(session: Session, app: Application, shots: list[bytes]) -> None:
    """Le immagini del modulo, cifrate. Non cambiano mai l'esito: con la cassaforte richiusa durante il modulo o il
    disco non scrivibile un modulo partito resta «inviata», senza immagini (mai «in_compilazione»)."""
    attempt = uuid.uuid4().hex[:8]  # un tentativo nuovo non sovrascrive le immagini dei precedenti
    for i, shot in enumerate(shots):
        try:
            path = save_file(f"screenshots/{app.id}/{attempt}-{i:02d}.png", shot, encrypted=True)
        except (VaultLocked, OSError):
            logger.warning("Immagini del modulo non salvate: cassaforte chiusa o disco non scrivibile")
            return
        _event(session, app, "screenshot", None, path)


def _freeze(app: Application, job: Job, sent_cv: bytes | None) -> None:
    """La copia del CV inviato non deve mai cambiare l'esito: il modulo è già partito. Con la cassaforte richiusa
    durante il modulo resta l'annuncio, senza il CV."""
    try:
        freeze(app, job, sent_cv)
    except (VaultLocked, OSError):
        logger.warning("CV inviato non salvato: cassaforte chiusa o disco non scrivibile")
        app.cv_snapshot = None


def _my_turn(session: Session, app: Application, turn: str | None) -> bool:
    """Dopo un rinvio per il ritmo vale solo il task con il gettone dell'ultimo rinvio (mai due corse insieme); un
    task con un gettone vale solo se quel rinvio è l'ultimo del giro in corso (mai su una candidatura riaperta)."""
    events = session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)
                          .order_by(col(ApplicationEvent.created_at))).all()
    opened = [e.created_at for e in events if e.kind == "in_compilazione"]
    deferred = [e for e in events if e.kind == "rimandata" and (not opened or e.created_at >= opened[-1])]
    if turn is None:
        return not deferred
    return bool(deferred) and turn == str(deferred[-1].id)


def run_form_task(payload: dict) -> dict:
    with Session(engine) as session:
        app = session.get(Application, uuid.UUID(payload["application_id"]))
        if app is None or app.status != "in_compilazione" or not _my_turn(session, app, payload.get("turn")):
            return {"saltata": True}
        try:
            tasks.report(10, "Apro il modulo dell'azienda e lo compilo con i tuoi dati")
            app = run_form(session, app, bool(payload.get("submit")), payload.get("url"),
                           auto=payload.get("auto") is not False)  # nel dubbio il cancello più severo
        except Exception as exc:  # noqa: BLE001 - la candidatura resta gestibile, mai bloccata
            session.rollback()
            reason = f"Errore durante la compilazione: {friendly(exc)}"
            if _submit_started(session, app):  # forse partita (§4.6): esito incerto, mai ripetuta da sola
                sent_outcome.mark_clicked(session, app)  # dopo `invio_in_corso`: conta nel tetto
                if app.sent_at is not None and app.sent_by is None:  # clic partito: chi l'ha fatto partire
                    app.sent_by = sender(payload.get("auto") is not False)
                app = stop(session, app, "esito_incerto", f"{reason}. {HALFWAY}")
            else:
                app = stop(session, app, "errore", reason)
            _release_if_unsent(session, app)
        return {"status": app.status}


# un solo tentativo: il modulo può aver già registrato la candidatura, mai ripetuto da solo (spec dell'invio §13)
tasks.register("application.form", run_form_task, lane="interactive", max_attempts=1)
