"""Registro delle azioni e controlli d'esito. Un'azione non riuscita lascia una riga, un errore nella pagina Errori
(ruolo «app», tipo «azione_fallita») e una notifica: l'utente lo vede subito e può chiedere all'Assistente di indagare.
Non fa mai fallire chi lo chiama."""

import builtins
import functools
import json
import logging
import re
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from sqlmodel import Session, col, delete, select

from searchjob.actions.models import ActionLog
from searchjob.core.errors import friendly, redact
from searchjob.privacy.pseudonymize import PiiMap, pseudonymize

log = logging.getLogger("searchjob")
KEEP = timedelta(days=30)
_ID = re.compile(r"/[0-9a-f]{8}-[0-9a-f-]{27,}|/[0-9a-f]{32}|/\d+(?=/|$)", re.I)
# solo valori veri: «chiave=valore», «"password": "…"», «Bearer …» e token dall'aspetto tecnico.
# «Password errata» o «Il token è scaduto» restano come sono.
_SECRET = re.compile(
    r"""((?:password|passw\w*|pwd|secret|token|chiave|api[_-]?key|key)["']?\s*[:=]\s*["']?)[^\s"',;]+""", re.I)
_BEARER = re.compile(r"(Bearer\s+)\S+", re.I)
_TOKEN = re.compile(r"\b(?:sk|pk|rk|ghp|gho|ghs|github_pat|xox[abp]|AIza)[-_A-Za-z0-9]{10,}")
_EXC = r"(?:[\w.]+\.)?([A-Z]\w*(?:Error|Exception|Locked|Timeout))"
_EXC_PAREN = re.compile(rf"\s*\({_EXC}\)")
_EXC_LEAD = re.compile(rf"^{_EXC}:.*$", re.S)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_URL_USER = re.compile(r"(\b[a-z][\w+.-]*://)[^/\s@]+@", re.I)  # «https://utente:password@host»
_SQL_VALUES = re.compile(r"\[parameters: .*")  # valori di una query SQL (hash, JSON del profilo): fino a fine riga
# (metodo, frammento del percorso) → nome dell'azione; il primo che corrisponde vince
LABELS: list[tuple[str, str, str]] = [
    ("POST", "/agent-errors/{id}/apply", "Applica la regola proposta"),
    ("POST", "/dev-changes/{id}/apply", "Applica la modifica"), ("POST", "/jobs/{id}/apply", "Candidatura veloce"),
    ("POST", "/search", "Avvia ricerca"), ("POST", "/sources/find", "Cerca nuove fonti"),
    ("POST", "/sources/activate", "Attiva fonti"), ("POST", "/sources/discover", "Scoperta delle fonti"),
    ("POST", "/connettori/", "Verifica di un collegamento"), ("PUT", "/settings/mail", "Salva l'account email"),
    ("POST", "/settings/mail/", "Verifica dell'email"), ("POST", "/documents", "Carica documenti"),
    ("DELETE", "/documents/", "Elimina un documento"), ("POST", "/cv", "Genera CV"),
    ("POST", "/confirm", "Conferma invio"),
    ("POST", "/followup", "Invia sollecito"), ("PUT", "/status", "Cambia stato della candidatura"),
    ("PUT", "/preferences", "Salva preferenze"), ("POST", "/keys", "Chiave API"),
    ("POST", "/proposals/", "Proposta del profilo"), ("POST", "/companies", "Aziende"),
    ("POST", "/outreach", "Candidature spontanee"), ("POST", "/backup", "Backup"),
    ("PUT", "/settings/app", "Salva impostazioni"), ("POST", "/vault", "Cassaforte"),
    ("POST", "/skill-demand", "Competenze richieste"),
]
TASK_LABELS = {
    "document.extract": "Lettura di un documento", "document.analyze": "Analisi di un documento",
    "search.run": "Ricerca annunci", "discovery.run": "Ricerca di nuove fonti", "job.import": "Importazione di un annuncio",
    "application.form": "Compilazione del modulo di candidatura", "profile.checks": "Controllo del profilo",
    "affinita.competenze": "Preparazione delle competenze richieste",
}


VERBS = {"POST": "Operazione", "PUT": "Salvataggio", "PATCH": "Modifica", "DELETE": "Eliminazione"}
AREAS = {"profiles": "profilo", "settings": "impostazioni", "agent-errors": "errori", "documents": "documenti",
         "applications": "candidature", "jobs": "annunci", "vault": "cassaforte", "catalog": "catalogo",
         "notifications": "notifiche", "dev-changes": "modalità sviluppatore"}
_ISSUES = {"greater_than_equal": "deve essere almeno {ge}", "less_than_equal": "deve essere al massimo {le}",
           "int_parsing": "deve essere un numero intero", "float_parsing": "deve essere un numero",
           "extra_forbidden": "campo non riconosciuto"}


def _path(path: str) -> str:
    """Solo il percorso dell'API: niente schema, host, query né «/api/v1» (il client manda anche URL completi)."""
    return _ID.sub("/{id}", urlsplit(path or "").path.removeprefix("/api/v1"))


def endpoint_of(method: str, path: str) -> str:
    return f"{method.upper()} {_path(path)}"[:200]


def label_for(method: str, path: str) -> str:
    method, path = method.upper(), _path(path)
    for m, fragment, label in LABELS:
        if m == method and fragment in path:
            return label
    first = (path.strip("/").split("/") or [""])[0]
    verb = VERBS.get(method, "Operazione")
    return f"{verb} in {AREAS[first]}" if first in AREAS else verb


def _issue(item: dict[str, Any]) -> str:
    if item.get("type") == "value_error":
        return str(item.get("msg", "")).removeprefix("Value error, ")
    text = _ISSUES.get(str(item.get("type")), "controlla il campo")
    return "Valore non valido: " + text.format_map({"ge": "", "le": "", **(item.get("ctx") or {})})


def friendly_name(name: str) -> str:
    """Dal solo nome di un'eccezione (finito in un testo) alla frase di `core.errors.friendly`."""
    return friendly(type(name, (Exception,), {})())


_CAMEL = re.compile(r"_?[A-Z][a-z0-9]*[A-Z]\w*")  # almeno due maiuscole («NoResultFound»): mai una parola italiana


def _loaded_exception_names() -> frozenset[str]:
    """Nomi di tutte le classi di eccezione caricate (Python, librerie, progetto), avvisi esclusi: i filtri non
    dipendono da un elenco di suffissi scritto a mano (errore 727). Una libreria non ancora importata in questo
    processo resta coperta solo dalle espressioni fisse."""
    seen: set[type[BaseException]] = {BaseException}
    todo: list[type[BaseException]] = [BaseException]
    while todo:
        sub: type[BaseException]
        for sub in todo.pop().__subclasses__():
            if sub not in seen and not issubclass(sub, Warning):
                seen.add(sub)
                todo.append(sub)
    return frozenset(c.__name__ for c in seen)


def _python_exception(name: str) -> bool:
    """«Exception», «KeyError»: eccezioni di Python; «Warning» no (anche se `sqlite3.Warning` è un'eccezione)."""
    cls = getattr(builtins, name, None)
    return isinstance(cls, type) and issubclass(cls, BaseException) and not issubclass(cls, Warning)


@functools.lru_cache(maxsize=1)
def _patterns(modules: int) -> tuple[re.Pattern[str], re.Pattern[str], re.Pattern[str]]:  # noqa: ARG001 - cache
    """(tra parentesi, all'inizio del testo seguito da «:», dentro la frase). Un nome di una parola sola che non è di
    Python («error», «Empty», «Warning») conta solo con il modulo davanti («struct.error»): da solo è una parola
    normale. Si rifà solo quando cambia il numero dei moduli caricati (`modules`), non a ogni testo."""
    names = _loaded_exception_names()
    own = {n for n in names if _CAMEL.fullmatch(n) or _python_exception(n)}
    camel = "|".join(re.escape(n) for n in sorted(own, key=len, reverse=True))
    word = "|".join(re.escape(n) for n in sorted(names - own, key=len, reverse=True))
    prefix = r"(?:[A-Za-z_]\w*\.)"
    exc = rf"(?<![\w.])(?:{prefix}*(?:{camel})|{prefix}+(?:{word}))(?!\w|\.\w)"
    return re.compile(rf"\s*\(({exc})\)"), re.compile(rf"^({exc}):.*$", re.S), re.compile(rf"{exc}:?")


def _exception_patterns() -> tuple[re.Pattern[str], re.Pattern[str], re.Pattern[str]]:
    return _patterns(len(sys.modules))


def _readable(text: str) -> str:
    """JSON di validazione e nomi di eccezioni → frasi in italiano (il dettaglio tecnico resta nel log)."""
    if text.startswith("[{"):
        try:
            issues = [i for i in json.loads(text) if isinstance(i, dict)]
            return "; ".join(dict.fromkeys(_issue(i) for i in issues)) or text
        except (ValueError, TypeError):
            pass
    if match := _EXC_LEAD.match(text):
        return friendly_name(match.group(1))
    paren, lead, _ = _exception_patterns()
    if match := lead.match(text):
        return friendly_name(match.group(1).rsplit(".", 1)[-1])
    text = _EXC_PAREN.sub(lambda m: f": {friendly_name(m.group(1))}", text)
    return paren.sub(lambda m: f": {friendly_name(m.group(1).rsplit('.', 1)[-1])}", text)


def _scrub(text: str) -> str:
    """Senza password, chiavi, credenziali o parametri negli indirizzi, email; pseudonimizzato e corto."""
    text = _TOKEN.sub("•••", _BEARER.sub(r"\1•••", _SECRET.sub(r"\1•••", text)))
    text = _EMAIL.sub("<EMAIL>", redact(_URL_USER.sub(r"\1•••@", text)))
    text = _SQL_VALUES.sub("[parameters: •••]", text)  # registri di prima di `hide_parameters` (core.db)
    return pseudonymize(text, PiiMap(), {})[:500]


def clean_message(text: str | None) -> str | None:
    """Per l'utente: corto, in italiano, senza nomi di eccezioni, password, chiavi né email."""
    if not text:
        return None
    return _scrub(_readable(" ".join(str(text).split())))


def home_pattern(home: str) -> re.Pattern[str]:
    """La cartella dell'utente in ogni forma in cui la scrive Python: barre normali, rovesciate o raddoppiate (repr di
    un percorso, «'C:\\\\Users\\\\nome'»), disco e nomi in minuscolo o maiuscolo."""
    parts = [re.escape(part) for part in re.split(r"[\\/]+", home)]
    return re.compile(r"[\\/]+".join(parts) + r"(?![\w.-])", re.I)


_HOME = home_pattern(str(Path.home()))


def clean_log_line(text: str) -> str:
    """Per l'indagatore: la riga del registro tiene il testo tecnico dell'eccezione («RuntimeError: smtp 535 …»),
    senza segreti, email, valori delle query SQL né la cartella dell'utente."""
    return _scrub(" ".join(_HOME.sub("~", text).split()))


# nomi che il modello può riprendere dal registro: anche quelli senza «Error» (smtplib, imaplib, socket) e il traceback
_AI_EXC = (r"(?:[\w.]+\.)?(?:[A-Z]\w*(?:Error|Exception|Locked|Timeout|Disconnected|Refused)"
           r"|IMAP4(?:_SSL)?\.(?:error|abort|readonly)|gaierror|herror)")
_AI_EXC_PAREN = re.compile(rf"\s*\({_AI_EXC}\)")
_AI_EXC_NAME = re.compile(rf"\b{_AI_EXC}\b:?")
_AI_TRACEBACK = re.compile(r"\bTraceback\b(?: \(most recent call last\))?:?")


def without_exception_names(text: str) -> str:
    """Testo dell'AI mostrato all'utente: via i nomi delle eccezioni che può aver ripreso dal registro."""
    text = _AI_TRACEBACK.sub("registro", _AI_EXC_PAREN.sub("", text))
    text = _AI_EXC_NAME.sub(lambda m: "" if m[0].endswith(":") else "errore", text)
    paren, _, name = _exception_patterns()
    text = name.sub(lambda m: "" if m[0].endswith(":") else "errore", paren.sub("", text))
    return re.sub(r" {2,}", " ", text).strip()


def mask_owner(session: Session, user_id: uuid.UUID, texts: list[str]) -> list[str]:
    """Pseudonimi con i dati noti di tutti i profili dell'utente, prima di qualunque invio."""
    from searchjob.ai.runner import known_values
    from searchjob.profiles.models import Profile

    known: dict[str, str] = {}
    for i, profile in enumerate(session.exec(select(Profile).where(Profile.owner_id == user_id)).all()):
        known |= {f"{key}_p{i}": value for key, value in known_values(session, profile.id).items()}
    pii = PiiMap()
    # senza numero: il runner rimaschera con la sua mappa e non deve scambiare i segnaposto
    return [re.sub(r"<([A-Z]+)_\d+>", r"<\1>", pseudonymize(t, pii, known)) for t in texts]


def record(session: Session, *, user_id: uuid.UUID | None, profile_id: uuid.UUID | None, method: str, path: str,
           status: int | None, message: str | None = None, task_id: uuid.UUID | None = None,
           action: str | None = None, outcome: str | None = None) -> ActionLog:
    outcome = outcome or ("ok" if status is not None and status < 400 else "errore")
    row = ActionLog(user_id=user_id, profile_id=profile_id, action=(action or label_for(method, path))[:120],
                    endpoint=endpoint_of(method, path), outcome=outcome, http_status=status,
                    message=clean_message(message) if outcome != "ok" else None, task_id=task_id)
    session.add(row)
    session.commit()
    session.refresh(row)
    if outcome != "ok":
        _report(session, row)
    return row


def _report(session: Session, row: ActionLog) -> None:
    """Errore nella pagina Errori e notifica (se c'è un profilo): mai un'eccezione verso chi ha chiamato."""
    try:
        from searchjob.agent_errors import service as agent_errors

        agent_errors.record(session, "app", "azione_fallita", f"{row.action}: {row.message or row.endpoint}",
                            profile_id=row.profile_id)
        if row.profile_id:
            from searchjob.notifications.service import notify

            notify(session, row.profile_id, "azione_fallita", f"Non riuscito: {row.action}"[:150],
                   row.message or "", link=f"/errori?azione={row.id}")
    except Exception:  # noqa: BLE001 - il registro non deve rompere l'azione dell'utente
        log.exception("Segnalazione di un'azione non riuscita")
        session.rollback()


def failures(session: Session, user_id: uuid.UUID, after: datetime) -> list[ActionLog]:
    return list(session.exec(select(ActionLog).where(
        ActionLog.user_id == user_id, col(ActionLog.outcome) != "ok", col(ActionLog.seen).is_(False),
        ActionLog.at > after).order_by(col(ActionLog.at))).all())


def expect_search(session: Session, *, user_id: uuid.UUID | None, profile_id: uuid.UUID | None, collected: int,
                  errors: list[str]) -> ActionLog | None:
    """«Avvia ricerca» riuscita ma senza annunci raccolti e con fonti in errore: l'utente deve saperlo."""
    if collected > 0 or not errors:
        return None
    return record(session, user_id=user_id, profile_id=profile_id, method="POST", path="/search", status=200,
                  action="Avvia ricerca", outcome="esito_mancato",
                  message="Nessun annuncio raccolto: " + "; ".join(errors[:3]))


def on_task_failure(task: Any) -> None:
    """Agganciato a core.tasks: un lavoro in background finito in errore è un esito mancato."""
    from searchjob.core.db import engine

    payload = task.payload or {}
    try:
        with Session(engine) as session:
            user = payload.get("user_id")
            profile = payload.get("profile_id")
            if not user and profile:
                from searchjob.profiles.models import Profile

                owner = session.get(Profile, uuid.UUID(profile))
                user = str(owner.owner_id) if owner else None
            record(session, user_id=uuid.UUID(user) if user else None,
                   profile_id=uuid.UUID(profile) if profile else None, method="TASK", path=f"/{task.kind}",
                   status=None, message=(task.error or "").split("\n")[0], task_id=task.id,
                   action=TASK_LABELS.get(task.kind, task.kind), outcome="esito_mancato")
    except Exception:  # noqa: BLE001 - come sopra
        log.exception("Registro di un task non riuscito")


def cleanup(session: Session, now: datetime | None = None) -> None:
    now = now or datetime.now(UTC)
    session.exec(delete(ActionLog).where(col(ActionLog.at) < now - KEEP))  # type: ignore[call-overload]
    session.commit()


def daily_cleanup() -> None:
    from searchjob.core.db import engine

    with Session(engine) as session:
        cleanup(session)


def _register() -> None:
    from searchjob.core import tasks
    from searchjob.core.config import settings

    tasks.on_failure(on_task_failure)
    if settings.SCHEDULE_SEARCH:
        tasks.register_periodic(daily_cleanup)


_register()
