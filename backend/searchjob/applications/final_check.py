"""Controlli di `gate.final` sui campi compilati nel modulo (spec dell'invio §6.1), dal più economico:

1. in «Da solo» una risposta trovata per somiglianza o senza provenienza ferma tutto (§4.5);
2. ogni campo preso dal profilo si confronta in locale: diverso → fermata, senza chiamare l'AI;
3. le risposte scritte dalla lettera passano la provenienza dei fatti e il filtro delle frasi dell'AI;
4. il Selezionatore riceve solo i segnaposti dei campi del profilo e il testo libero già filtrato per tipo.
I file non vanno mai all'AI. Qui non si rifà nulla (§4.7): il modulo è già compilato."""

from typing import TYPE_CHECKING, Any

from sqlmodel import Session

from searchjob.ai.runner import AllModelsFailed
from searchjob.applications import redact, selector
from searchjob.applications.stops import Block
from searchjob.cv import provenance, unsupported
from searchjob.jobs import posting_for_ai
from searchjob.jobs.models import Job
from searchjob.profiles import Sheet, written_by_user

if TYPE_CHECKING:
    from searchjob.applications.gate import Filled

FREE_SOURCES = ("banca", "alias", "lettera")
LABELS = {"nome": "Nome", "cognome": "Cognome", "nome_completo": "Nome e cognome", "email": "Email",
          "telefono": "Telefono", "citta": "Città", "linkedin": "LinkedIn", "data_nascita": "Data di nascita",
          "indirizzo": "Indirizzo", "cap": "CAP", "codice_fiscale": "Codice fiscale",
          "privacy_consenso": "Consenso privacy"}
AI_DOWN = "Il Selezionatore non ha risposto (AI non disponibile): l'invio aspetta te"


def _label(item: Filled) -> str:
    return LABELS.get(item.canonical, item.canonical.replace("_", " "))


def _few(items: list[str], limit: int = 3) -> str:
    """I primi motivi e «e altri N» (messaggi limitati)."""
    head = "; ".join(items[:limit])
    return head + (f"; e altri {len(items) - limit}" if len(items) > limit else "")


def _by_the_boss(session: Session, profile: Any, item: Filled) -> bool:
    """Risposta della banca scritta dal capo: è sua, non si verifica come un testo dell'AI. Tutto il resto (lettera,
    risposte nate dalla scheda, alias, origine non nota) passa la provenienza dei fatti e il filtro dell'AI."""
    return item.source in ("banca", "somiglianza") and written_by_user(session, profile.id, item.ref)


def check(session: Session, profile: Any, job: Job, filled: list[Filled], *, auto: bool) -> Block | None:
    """Perché non cliccare (`None` = si clicca). `auto`: «Da solo»; il clic del capo accetta la somiglianza come
    testo libero (§6.1)."""
    fields = [f for f in filled if not f.file]
    if auto and (loose := [f for f in fields if f.source == "somiglianza" or not f.ref]):
        return Block("domanda_senza_risposta", "Risposta senza provenienza esatta (" +
                     ", ".join(_label(f) for f in loose[:3]) + "): «Da solo» non la usa, conferma tu")
    known = redact.Known.of(profile)
    tokens: list[str] = []
    for f in (f for f in fields if f.source == "profilo"):
        token = redact.placeholder(f.canonical, f.text, known)
        if redact.differs(token):
            return Block("fedelta", f"Il campo «{_label(f)}» del modulo non corrisponde al profilo: controlla "
                                    "prima di inviare")
        tokens.append(token)
    free = [f for f in fields if f.source != "profilo"]  # banca, alias, lettera; somiglianza solo nel clic manuale
    sheet = Sheet.model_validate(profile.sheet or {})
    for f in (f for f in free if not _by_the_boss(session, profile, f)):
        if leaks := selector.leaks(f.text):
            return Block("selezionatore", f"Risposta «{_label(f)}» da rivedere: " + _few(leaks))
        if invented := unsupported(provenance(sheet, f.text)):
            return Block("fedelta", "Una risposta contiene fatti che il profilo non ha: " +
                         _few([f"«{p.sentence[:80]}»" for p in invented]))
    if not free:
        return None  # solo campi del profilo, già confrontati: niente da far leggere all'AI
    payload = {"compito": "risposte", "annuncio": posting_for_ai(job.data or {}),
               "risposte": [{"campo": redact.redact(f.label, known) if f.label else _label(f),
                             "testo": redact.redact(f.text, known)} for f in free],
               "dati_del_profilo": tokens}
    try:
        verdict = selector.judge(session, profile.id, payload)
    except AllModelsFailed:
        return Block("ai_non_disponibile", AI_DOWN)
    if verdict.passes:
        return None
    return Block("selezionatore", f"Il Selezionatore ferma l'invio (voto {verdict.vote}/10): " +
                 (_few(list(verdict.weaknesses)) or "candidatura debole"))
