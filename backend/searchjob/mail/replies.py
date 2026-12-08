"""Risposte delle aziende: lettura in sola lettura, abbinamento alla candidatura, classificazione
(prima parole chiave, poi il ruolo Smistatore solo nei casi dubbi) e stato aggiornato senza mai indovinare."""

import hashlib
import re
import time
import unicodedata
import uuid
from datetime import UTC, date, datetime, timedelta
from email.utils import parseaddr
from typing import Any, Literal
from zoneinfo import ZoneInfo

from sqlmodel import Session, select

from searchjob.ai.runner import AllModelsFailed, run_role, unattended
from searchjob.applications import outside_channel_label
from searchjob.applications.models import Application, ApplicationEvent, MailAccount
from searchjob.companies.outreach import handle_reply
from searchjob.core import clock, tasks
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.core.itdates import future_dates as _dates
from searchjob.core.vault import VaultLocked, vault
from searchjob.jobs.contacts import strip_contacts, strip_people
from searchjob.jobs.legal import current_salary_request
from searchjob.jobs.models import Job
from searchjob.jobs.scam import official_domain_violation
from searchjob.mail import imap
from searchjob.mail.models import MailSeen
from searchjob.notifications.service import notify
from searchjob.privacy import sanitize_external
from searchjob.profiles import normalize_name
from searchjob.profiles.models import Profile

_NOREPLY = re.compile(r"no-?reply|do-?not-?reply|mailer-daemon|notifications?@", re.I)
Category = Literal["colloquio", "rifiuto", "documenti", "conferma", "altro"]
ROME = ZoneInfo("Europe/Rome")
WINDOW = timedelta(days=120)
EXCERPT = 300
AI_TEXT = 4000
FREE_MAIL = {"gmail.com", "libero.it", "hotmail.com", "hotmail.it", "yahoo.com", "yahoo.it", "outlook.com",
             "outlook.it", "live.it", "virgilio.it", "tiscali.it", "alice.it", "icloud.com"}
# Ordine: il rifiuto vince sul «grazie per la candidatura»; la newsletter non cambia nulla
_RULES: list[tuple[Category, re.Pattern[str]]] = [(c, re.compile(rx, re.I)) for c, rx in [
    ("altro", r"newsletter|annulla (l.)?iscrizione|disiscriv|unsubscribe"),
    ("rifiuto", r"non e stat[oa] selezionat|non potremo procedere|non possiamo procedere|"
                r"(proseguire|procedere|continuare) con altri candidati|scelto altri candidati|"
                r"non rientra|assegnata ad altr|not (to )?move forward|not been selected"),
    ("colloquio", r"colloquio|incontro conoscitivo|interview|fissare un appuntamento|conoscerla di persona"),
    ("documenti", r"documenti|attestat|certificat|allegare|inviarci copia"),
    ("conferma", r"abbiamo ricevuto|ricevuto il tuo cv|conferma (automatica )?di ricezione|e stata ricevuta|"
                 r"we have received|thank you for applying|grazie per aver applicato"),
]]
_STATUS: dict[str, str] = {"colloquio": "colloquio", "rifiuto": "rifiutata", "altro": "risposta"}
_RANK = {"inviata": 0, "risposta": 1, "colloquio": 2, "offerta": 3}
_last_poll = float("-inf")  # `time.monotonic()` su Windows parte dall'accensione: il primo giro non aspetta un'ora
_last_read: dict[uuid.UUID, date] = {}  # ultimo giorno letto per profilo (in memoria: al riavvio si rilegge, MailSeen evita doppioni)


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def message_text(msg: imap.AlertMessage) -> str:
    raw = msg.text or ""
    if not raw.strip() and msg.html:
        raw = sanitize_external(msg.html)[0]
    return sanitize_external(raw)[0]


def parse_interview_at(text: str, sent: datetime) -> datetime | None:
    """Data e ora del colloquio («20/11/2026 alle 10:30», «3 dicembre alle ore 15»), in ora italiana."""
    t = _fold(text)
    hour = re.search(r"\b(?:alle|ore|h)\s*(?:ore\s*)?(\d{1,2})(?:[:.](\d{2}))?\b", t)
    dates = _dates(t, sent)
    if not (hour and dates):
        return None
    _, day = min(dates, key=lambda d: abs(d[0] - hour.start()))  # la data più vicina all'ora
    try:
        return day.replace(hour=int(hour.group(1)), minute=int(hour.group(2) or 0))
    except ValueError:
        return None


# Commiato in testa a una riga breve («Cordiali saluti,», «Un saluto, Anna») o separatore «-- »: da lì in giù
# firma e messaggi citati. Dentro una frase lunga («Le porgiamo i nostri saluti e…») non conta
_SIGN_OFF = re.compile(r"^[ \t]*(--[ \t]*$|(?:(?:cordiali|distinti|cari|molti|i migliori)[ \t]+saluti|saluti(?:[ \t]+cordiali)?"
                       r"|un[ \t]+(?:cordiale[ \t]+)?saluto|(?:best|kind|warm)[ \t]+regards|regards|cordialmente"
                       r"|a[ \t]+presto)\b)(?=[^\n]{0,40}$)"
                       # «Grazie», «Thanks», «Best», «Buona giornata» aprono anche le frasi («Grazie per la
                       # candidatura»): valgono solo da soli o con un nome dopo la virgola
                       r"|^[ \t]*((?:grazie(?:[ \t]+mille)?|thanks|thank[ \t]+you|best|buona[ \t]+(?:giornata|serata)"
                       r"|buon[ \t]+(?:lavoro|proseguimento))[ \t]*[,!.]?)"
                       r"(?=[ \t]*(?:(?-i:[A-ZÀ-Ý][\w'’.-]*)(?:[ \t]+(?-i:[A-ZÀ-Ý][\w'’.-]*)){0,2}[ \t]*)?$)",
                       re.I | re.M)


# Inizio di un messaggio citato anche senza saluti: «Il … ha scritto:» / «On … wrote:» a fine riga (anche su due
# righe, come Gmail), «-----Messaggio originale-----», l'intestazione «Da:» seguita entro 2 righe da «Inviato:»/«Data:»
_QUOTE_HEAD = re.compile(
    r"^[ \t]*(?:(?:il|on)\b[^\n]{0,200}(?:\n[^\n]{0,80})?\b(?:ha scritto|wrote)[ \t]*:[ \t]*$"
    r"|-{2,}[ \t]*(?:messaggio originale|messaggio inoltrato|original message|forwarded message)[ \t]*-*[ \t]*$"
    r"|(?:da|from)[ \t]*:[^\n]*\n(?:[^\n]*\n){0,2}?[ \t]*(?:inviato|sent|data|date)[ \t]*:)", re.I | re.M)
_QUOTED_LINE = re.compile(r"^[ \t]*>[^\n]*(?:\n|$)", re.M)


def _opening(text: str, at: int) -> bool:
    """Prima di `at` al più una riga non vuota (il saluto «Gentile candidata,»)."""
    return sum(1 for line in text[:at].splitlines() if line.strip()) <= 1


def ai_body(text: str) -> str:
    """Il corpo che può andare allo Smistatore (spec invio automatico avanzato §6.4): senza firma né messaggi citati
    (dopo i saluti, dopo un'intestazione di citazione, righe «>»), senza referenti, email e telefoni (dati di terzi).
    Il testo è già passato da `sanitize_external`."""
    if (m := _QUOTE_HEAD.search(text)) and m.start() > 0:  # prima la citazione: i suoi commiati non contano
        text = text[:m.start()]
    found = list(_SIGN_OFF.finditer(text))
    # «Grazie!» in apertura (al più il saluto prima, I0 rifiniture) non è la firma se più giù c'è un altro commiato
    # che non sia il solo separatore «--»
    m = next((s for i, s in enumerate(found) if s.group(2) is None or not _opening(text, s.start())
              or not any(f.group(0).strip() != "--" for f in found[i + 1:])), None)
    if m and m.start() > 0:
        text = text[:m.end(1) if m.group(1) is not None else m.end(2)]
    return strip_contacts(strip_people(_QUOTED_LINE.sub("", text)))[:AI_TEXT]


def classify_reply(session: Session, profile_id: uuid.UUID, msg: imap.AlertMessage) -> tuple[Category, datetime | None]:
    text = message_text(msg)
    folded = _fold(f"{msg.subject} {text}")
    sent = msg.date or datetime.now(UTC)
    if _RULES[0][1].search(folded):
        return "altro", None  # newsletter
    found = [c for c, pattern in _RULES[1:] if pattern.search(folded)]
    if len(found) == 1:
        return found[0], parse_interview_at(text, sent) if found[0] == "colloquio" else None
    try:  # nessun segnale o segnali in conflitto (es. conferma automatica che cita il colloquio): decide l'AI
        result = run_role("smistatore", {"oggetto": sanitize_external(msg.subject or "")[0], "testo": ai_body(text)},
                          profile_id=profile_id, session=session)
    except AllModelsFailed:
        return ("conferma" if "conferma" in found else "altro"), None
    category = result.get("category") if result.get("category") in ("colloquio", "rifiuto", "documenti",
                                                                       "conferma", "altro") else "altro"
    when = None
    if category == "colloquio" and result.get("interview_at"):
        try:
            when = datetime.fromisoformat(str(result["interview_at"]))
            when = when if when.tzinfo else when.replace(tzinfo=ROME)  # l'AI scrive l'ora italiana
        except ValueError:
            when = None
    return category, when  # type: ignore[return-value]


def _domain(value: str | None) -> str:
    if not value:
        return ""
    value = value.split("@")[-1] if "@" in value else re.sub(r"^https?://", "", value).split("/")[0]
    return value.lower().removeprefix("www.")


def _related(a: str, b: str) -> bool:
    """Stesso dominio o sottodominio (careers.acme.it ~ acme.it)."""
    return bool(a and b) and (a == b or a.endswith("." + b) or b.endswith("." + a))


def match_application(session: Session, profile: Any, msg: imap.AlertMessage) -> Application | None:
    """La candidatura a cui risponde l'email; con zero o più candidate possibili restituisce None."""
    name, address = parseaddr(msg.sender)
    sender_domain = _domain(address)
    since = datetime.now(UTC) - WINDOW
    apps = session.exec(select(Application).where(Application.profile_id == profile.id,
                                                  Application.sent_at >= since)).all()  # type: ignore[operator]
    subject = _fold(f"{msg.subject} {name}")
    found = []
    for app in apps:
        job = session.get(Job, app.job_id)
        data = job.data if job else {}
        domains = {_domain(data.get("apply_email")), _domain(data.get("apply_url")), _domain(job.url if job else None)}
        by_domain = sender_domain not in FREE_MAIL and any(_related(sender_domain, d) for d in domains if d)
        company = normalize_name(data.get("company"))
        by_name = bool(company) and len(company) > 3 and _fold(company) in subject
        if by_domain or by_name:
            found.append(app)
    if len(found) > 1:  # risposta ambigua: si avvisa l'utente, lo stato non cambia
        notify(session, profile.id, "risposta", f"Risposta da abbinare: {msg.subject[:120]}",
               "Più candidature possibili: aggiorna tu lo stato giusto", link="/candidature")
    return found[0] if len(found) == 1 else None


def _bulk(msg: imap.AlertMessage) -> bool:
    """Newsletter e comunicazioni di massa: non sono risposte alla candidatura."""
    return bool(_RULES[0][1].search(_fold(f"{msg.subject} {message_text(msg)}")))


def _digest(msg: imap.AlertMessage) -> str:
    key = msg.message_id or f"{msg.sender}|{msg.subject}|{msg.date}"
    return hashlib.sha256(key.encode()).hexdigest()


def _reply_like(msg: imap.AlertMessage, job: Job | None) -> bool:
    """Una vera risposta: «Re:» nell'oggetto o il titolo dell'annuncio citato (non una promozione dell'azienda)."""
    title = _fold((job.data if job else {}).get("title") or "")
    text = _fold(f"{msg.subject} {message_text(msg)}")
    return bool(re.match(r"\s*(re|r|fwd?|i)\s*:", msg.subject or "", re.I)) or (len(title) > 3 and title in text)


def _confirm_outside(session: Session, app: Application) -> None:
    """F24: una candidatura «segnata da te» è confermata dalla prima risposta vera dell'azienda (un solo evento)."""
    if outside_channel_label(app.channel) is None:  # inviata da SearchJob: la conferma c'è già
        return
    done = session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id,
                                                       ApplicationEvent.kind == "conferma_da_posta")).first()
    if done is None:
        session.add(ApplicationEvent(application_id=app.id, kind="conferma_da_posta",
                                     detail="L'azienda ha risposto: la candidatura risulta ricevuta"))


def _apply(session: Session, app: Application, category: Category, when: datetime | None, excerpt: str,
           reply_like: bool = True, *, received: datetime | None = None) -> None:
    """`received`: ora di arrivo della mail (`msg.date`), salvata sull'evento: l'esito dell'invio conta solo le
    risposte arrivate dopo il clic (`applications/sent_outcome.email_arrived`), non quelle lette dopo."""
    now = datetime.now(UTC)
    at = min(received if received.tzinfo else received.replace(tzinfo=UTC), now) if received else now  # mai nel futuro
    session.add(ApplicationEvent(application_id=app.id, kind=f"risposta_{category}", detail=excerpt[:EXCERPT],
                                 created_at=at))
    if category == "altro" and not reply_like:
        return  # email generica dell'azienda (es. promozione): solo nello storico, lo stato non cambia
    _confirm_outside(session, app)  # scelta dichiarata: ogni risposta vera, anche un rifiuto, prova che l'azienda ha ricevuto
    job =session.get(Job, app.job_id)
    company = (job.data if job else {}).get("company") or "un'azienda"
    if category != "conferma":
        kind = {"colloquio": "colloquio", "documenti": "serve_intervento"}.get(category, "risposta")
        notify(session, app.profile_id, kind, f"Risposta da {company}: {category}", excerpt[:EXCERPT],
               link=f"/candidature?app={app.id}")
    if app.status_manual or category == "conferma":
        return  # lo stato messo a mano non cambia mai; una conferma automatica non è una risposta
    if category == "documenti":
        app.status, app.reason = "serve_intervento", "L'azienda chiede documenti o informazioni: rispondi tu"
    elif category == "rifiuto":
        app.status = "rifiutata"
    elif _RANK.get(_STATUS[category], 0) > _RANK.get(app.status, 99):  # mai all'indietro
        app.status = _STATUS[category]
    if category == "colloquio" and when:
        app.interview_at = when
    app.updated_at = datetime.now(UTC)
    session.add(app)


def fetch_inbox(account: MailAccount, password: str, since: date) -> list[imap.AlertMessage]:
    return imap.fetch_messages(account, password, account.replies_folder, since)


@unattended()
def process_replies(session: Session, profile: Any) -> int:
    """Legge le risposte e aggiorna le candidature abbinate con certezza; restituisce quante ne ha aggiornate."""
    from searchjob.applications.accounts import pick_account

    account = pick_account(session, profile)
    if account is None:
        return 0
    try:
        password = vault.get_secret(f"smtp:{account.address}") or ""
    except VaultLocked:
        return 0
    updated, today = 0, clock.today_rome()
    last = _last_read.get(profile.id)  # solo la posta nuova (con un giorno di margine), non 14 giorni ogni ora
    since = max(today - timedelta(days=14), last - timedelta(days=1)) if last else today - timedelta(days=14)
    messages = fetch_inbox(account, password, since)
    _last_read[profile.id] = today
    for msg in messages:
        digest = _digest(msg)
        if session.get(MailSeen, (profile.id, digest)):
            continue
        session.add(MailSeen(profile_id=profile.id, digest=digest))
        from searchjob.contacts.ingest import handle_contact_reply

        if outcome := handle_reply(session, profile, msg) or handle_contact_reply(session, profile, msg):
            # candidature spontanee e email della rubrica: rimbalzi e «non contattare»
            title = ("Email rimbalzata: l'azienda va contattata a mano" if outcome == "rimbalzo"
                     else "Un'azienda ha chiesto di non essere ricontattata: bloccata per sempre")
            notify(session, profile.id, "risposta", title, msg.subject[:200], link="/aziende")
            session.commit()
            continue
        app = None if _bulk(msg) else match_application(session, profile, msg)
        sender = parseaddr(msg.sender)[1].rsplit("@", 1)[-1].lower()
        if app is None and (warning := official_domain_violation(sender, f"{msg.subject} {message_text(msg)}")):
            # solo le email che non vengono da un'azienda a cui ti sei candidato: citare l'INPS è normale
            notify(session, profile.id, "serve_intervento", f"Email sospetta: {msg.subject[:100]}", warning,
                   link="/candidature")
        if app is not None:
            if found := current_salary_request(message_text(msg), profile):
                session.add(ApplicationEvent(application_id=app.id, kind="richiesta_retribuzione",
                                             detail=f"{found['avviso']} Risposta suggerita: {found['risposta']}"[:1000]))
                notify(session, profile.id, "serve_intervento", "L'azienda chiede la retribuzione attuale",
                       found["avviso"], link=f"/candidature?app={app.id}")
            session.commit()  # niente scritture aperte durante la chiamata AI (regole 148–149)
            category, when = classify_reply(session, profile.id, msg)
            if category != "conferma" and not _NOREPLY.search(parseaddr(msg.sender)[1]):
                from searchjob.contacts.ingest import (
                    record_reply,  # in rubrica solo le risposte di persone
                )

                record_reply(session, profile, app, msg.sender, msg.subject or "", msg.date or datetime.now(UTC))
            _apply(session, app, category, when, f"{msg.subject}: {message_text(msg)}",
                   _reply_like(msg, session.get(Job, app.job_id)), received=msg.date)
            updated += 1
        session.commit()
    return updated


def poll_replies() -> None:
    """Chiamata dal worker ogni minuto; legge davvero al massimo una volta l'ora per profilo."""
    global _last_poll
    if time.monotonic() - _last_poll < 3600:
        return
    _last_poll = time.monotonic()
    with Session(engine) as session:
        for profile in session.exec(select(Profile)).all():
            if session.exec(select(Application).where(Application.profile_id == profile.id,
                                                      Application.sent_at != None)).first():  # noqa: E711
                try:
                    process_replies(session, profile)
                except Exception:  # noqa: BLE001 - una casella irraggiungibile non ferma gli altri profili
                    session.rollback()


if settings.SCHEDULE_SEARCH:
    tasks.register_periodic(poll_replies)
