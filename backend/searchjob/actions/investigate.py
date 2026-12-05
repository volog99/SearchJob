"""«Indaga»: l'Assistente (ruolo Indagatore) spiega un'azione non riuscita e propone la soluzione.

Al modello va solo il contesto tecnico (azione, messaggio, poche righe del registro del server), pseudonimizzato da
`run_role`; per gli errori di servizi esterni prima una ricerca web con il solo messaggio tecnico. Solo al clic, una
volta per azione (il risultato si salva)."""

import re
import uuid
from pathlib import Path
from typing import Any

from sqlmodel import Session, select

from searchjob.actions.models import ActionLog
from searchjob.actions.service import clean_message, mask_owner
from searchjob.ai.runner import run_role
from searchjob.jobs.websearch import get_backend
from searchjob.profiles.models import Profile

ESTIMATE_TOKENS = 2500
EXTERNAL = re.compile(r"gmail|google|outlook|hotmail|office365|imap|smtp|tavily|brave|osrm|openstreetmap|openrouter|"
                      r"anthropic|openai|gemini|adzuna|jooble|\b[45]\d\d\b|ssl|certificate|timed? ?out", re.I)

# righe che continuano la precedente: rientrate, «Traceback…», oppure «NomeErrore: testo»
_CONTINUATION = re.compile(r"\s|Traceback\b|[\w.]+(Error|Exception|Warning)\b")


def _log_lines(endpoint: str, task_id: uuid.UUID | None = None, limit: int = 12) -> list[str]:
    from searchjob.core.logs import LOG_PATH

    try:
        lines = LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()[-300:]
    except OSError:
        return []
    if endpoint.startswith("TASK "):
        # solo la riga di questo lavoro: lo stesso tipo gira per altri utenti. Il traceback resta nel file (porta
        # percorsi del PC e righe di codice)
        own = [line for line in lines if task_id and f"[{task_id}]" in line][-limit:]
        return [clean_message(line.replace(str(Path.home()), "~")) or "" for line in own]
    path = endpoint.split(" ", 1)[-1].split("{")[0].rstrip("/")
    if not path:
        return []
    picked: list[str] = []
    ours = False  # dentro il blocco di una riga dell'azione: le righe di seguito (traceback) sono sue
    for line in lines:
        if path in line:
            ours = True
        elif not _CONTINUATION.match(line):
            ours = False  # riga di un'altra richiesta: può parlare di un altro utente, non va all'AI
        if ours:
            picked.append(line)
    return [clean_message(ln) or "" for ln in picked[-limit:]]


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


def investigate(session: Session, user_id: uuid.UUID, log_id: uuid.UUID) -> dict[str, Any]:
    row = session.get(ActionLog, log_id)
    if row is None or row.user_id != user_id:
        raise LookupError("Azione non trovata")
    if row.investigation:
        return row.investigation
    message = row.message or ""
    payload: dict[str, Any] = {"azione": row.action, "esito": row.outcome, "messaggio": message,
                               "stato_http": row.http_status, "operazione": row.endpoint,
                               "registro": _log_lines(row.endpoint, row.task_id)}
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
    row.investigation, row.seen = out, True
    session.add(row)
    session.commit()
    return out
