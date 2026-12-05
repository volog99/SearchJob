"""«Indaga»: l'Assistente (ruolo Indagatore) spiega un'azione non riuscita e propone la soluzione.

Al modello va solo il contesto tecnico (azione, messaggio, poche righe del registro del server), pseudonimizzato da
`run_role`; per gli errori di servizi esterni prima una ricerca web con il solo messaggio tecnico. Solo al clic, una
volta per azione (il risultato si salva)."""

import re
import uuid
from typing import Any

from sqlmodel import Session, select

from searchjob.actions.models import ActionLog
from searchjob.actions.service import (
    clean_log_line,
    endpoint_of,
    mask_owner,
    without_exception_names,
)
from searchjob.ai.runner import run_role
from searchjob.jobs.websearch import get_backend
from searchjob.profiles.models import Profile

ESTIMATE_TOKENS = 2500
EXTERNAL = re.compile(r"gmail|google|outlook|hotmail|office365|imap|smtp|tavily|brave|osrm|openstreetmap|openrouter|"
                      r"anthropic|openai|gemini|adzuna|jooble|\b[45]\d\d\b|ssl|certificate|timed? ?out", re.I)

# ogni voce del registro comincia con data e ora; le righe senza (traceback, messaggi su più righe) sono della voce sopra
_HEADER = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d")
# etichetta di `core.logs`, subito dopo il nome del logger: chi ha fatto la richiesta e quale («-» fuori da una richiesta)
_TAG = re.compile(r"(?P<head>\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\S* \S+ \S+: )"
                  r"\[u=(?P<user>[0-9a-f-]{36}|-) (?P<request>[A-Z]+ \S+|-)\] ?")


def _records(lines: list[str]) -> list[list[str]]:
    """Righe raggruppate per voce. Un pezzo iniziale senza data (traceback tagliato dalle 300 righe) è una voce a sé
    senza etichetta: non si sa di chi sia."""
    records: list[list[str]] = []
    for line in lines:
        if _HEADER.match(line) or not records:
            records.append([line])
        else:
            records[-1].append(line)
    return records


def _strip_tag(line: str) -> str:
    """L'etichetta serve solo a scegliere le righe: all'AI non vanno id dell'utente né percorsi con gli id."""
    match = _TAG.match(line)
    return match["head"] + line[match.end():] if match else line


def _mine(header: str, endpoint: str, user_id: uuid.UUID | None, superuser: bool) -> bool:
    """La voce è della richiesta indagata e di chi indaga. Senza etichetta (registro di prima, lavori in background)
    o di un altro utente: solo l'amministratore la vede."""
    match = _TAG.match(header)
    request = match["request"] if match else "-"
    same_request = request != "-" and endpoint_of(*request.split(" ", 1)) == endpoint
    if superuser:
        path = endpoint.split(" ", 1)[-1].split("{")[0].rstrip("/")
        return same_request or (request == "-" and bool(path) and path in header)
    return same_request and user_id is not None and match is not None and match["user"] == str(user_id)


def _log_lines(endpoint: str, task_id: uuid.UUID | None = None, limit: int = 12, *,
               user_id: uuid.UUID | None = None, superuser: bool = False) -> list[str]:
    from searchjob.core.logs import LOG_PATH

    try:
        lines = LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()[-300:]
    except OSError:
        return []
    if endpoint.startswith("TASK "):
        # solo la riga di questo lavoro: lo stesso tipo gira per altri utenti. Il traceback resta nel file (porta
        # percorsi del PC e righe di codice)
        own = [line for line in lines if task_id and f"[{task_id}]" in line][-limit:]
        return [clean_log_line(_strip_tag(line)) for line in own]
    picked = [line for record in _records(lines) if _mine(record[0], endpoint, user_id, superuser)
              for line in record]  # con la voce anche le sue righe di seguito (traceback)
    # testo tecnico compreso («RuntimeError: smtp 535 …»): è ciò che serve all'indagatore (errore 694)
    return [clean_log_line(_strip_tag(ln)) for ln in picked[-limit:]]


def _technical(lines: list[str]) -> str:
    """Il testo tecnico dei lavori in background finiti male: il messaggio salvato è già la frase per l'utente."""
    marked = (line.split("non riuscita: ", 1) for line in lines if "Operazione /" in line)
    return " ".join(parts[1] for parts in marked if len(parts) == 2)


def _public_terms(detail: str) -> str:
    """Per un lavoro in background il testo libero non va al motore di ricerca (può avere nomi che nessun
    riconoscitore vede): solo il tipo di errore, i nomi dei servizi e i codici."""
    kind = detail.split(":", 1)[0] if ":" in detail else ""
    found = dict.fromkeys(m.lower() for m in EXTERNAL.findall(detail))
    return " ".join([kind if kind.isidentifier() else "", *found]).strip()


def _web(query: str) -> list[dict[str, str]]:
    try:
        results = get_backend().search(query, max_results=5)
    except Exception:  # noqa: BLE001 - senza ricerca web l'indagine va avanti con il resto
        return []
    return [{"titolo": r.title[:200], "estratto": r.snippet[:300], "url": r.url} for r in results]


def investigate(session: Session, user_id: uuid.UUID, log_id: uuid.UUID, *, superuser: bool = False) -> dict[str, Any]:
    """`superuser`: l'amministratore vede anche le righe del registro senza utente o di altri utenti."""
    row = session.get(ActionLog, log_id)
    if row is None or row.user_id != user_id:
        raise LookupError("Azione non trovata")
    if row.investigation:
        return row.investigation
    message = row.message or ""
    payload: dict[str, Any] = {"azione": row.action, "esito": row.outcome, "messaggio": message,
                               "stato_http": row.http_status, "operazione": row.endpoint,
                               "registro": _log_lines(row.endpoint, row.task_id, user_id=user_id,
                                                      superuser=superuser)}
    detail = _technical(payload["registro"])
    payload["messaggio"], *payload["registro"] = mask_owner(session, user_id, [message, *payload["registro"]])
    if row.endpoint.startswith("TASK "):
        if terms := _public_terms(detail) if EXTERNAL.search(detail) else "":
            payload["ricerca_web"] = _web(f"{terms} errore soluzione")
    elif EXTERNAL.search(f"{message} {row.endpoint}"):
        technical = re.sub(r"<[A-Z]+(_\d+)?>", "", message)[:200]  # solo il testo tecnico, senza segnaposto
        payload["ricerca_web"] = _web(f"{technical} errore soluzione")

    profile_id = row.profile_id
    if profile_id is None:
        first = session.exec(select(Profile).where(Profile.owner_id == user_id)).first()
        profile_id = first.id if first else None
    out = run_role("indagatore", payload, profile_id=profile_id, session=session)  # type: ignore[arg-type]
    allowed = {f["url"] for f in payload.get("ricerca_web", [])}
    out["fonti"] = [f for f in out.get("fonti") or [] if f.get("url") in allowed]  # mai indirizzi inventati
    for key in ("causa", "soluzione"):  # il modello vede il registro tecnico: all'utente non vanno nomi di eccezioni
        if isinstance(out.get(key), str):
            out[key] = without_exception_names(out[key])
    row.investigation, row.seen = out, True
    session.add(row)
    session.commit()
    return out
