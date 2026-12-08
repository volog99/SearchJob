"""Motori di ricerca per azienda e agenzia (spec §5): solo estratti dei risultati, nessuna pagina letta.

Le domande vanno a `ctx.search` (`websearch.get_backend()`: Tavily, Brave o ddgs) e non contengono mai il nome di
una persona: per il selezionatore c'è `person.py`, che usa solo `ctx.search_person`."""

from searchjob.inquiry.collectors.common import evidence, query_name
from searchjob.inquiry.policy import SEARCH_CAPS, EngineGuard, host_of
from searchjob.inquiry.types import (
    Category,
    CollectContext,
    Evidence,
    SourceStatus,
    Subject,
)
from searchjob.jobs import DdgsBackend, SearchBackend

PER_QUERY = 5  # risultati per domanda: 14 domande × 5 ≈ il tetto di prove della sintesi

Query = tuple[Category, str]

COMPANY: list[Query] = [
    ("dipendenti", '"{n}" recensioni site:glassdoor.it'),
    ("dipendenti", '"{n}" recensioni site:it.indeed.com'),
    ("dipendenti", '"{n}" opinioni dipendenti'),
    ("clienti", '"{n}" site:it.trustpilot.com'),
    ("clienti", '"{n}" recensioni clienti'),
    ("notizie", '"{n}" truffa'),
    ("notizie", '"{n}" denuncia'),
    ("notizie", '"{n}" stipendi non pagati'),
    ("notizie", '"{n}" licenziamenti'),
    ("notizie", '"{n}" causa lavoro'),
    ("notizie", '"{n}" sciopero'),
    ("notizie", '"{n}" fallimento'),
    ("community", '"{n}" forum lavoro'),
    ("community", '"{n}" site:linkedin.com/company'),  # LinkedIn: solo estratto e link, mai letto (scelta 1A)
]
AGENCY: list[Query] = [
    ("dipendenti", '"{n}" recensioni site:glassdoor.it'),
    ("dipendenti", '"{n}" recensioni site:it.indeed.com'),
    ("clienti", '"{n}" site:it.trustpilot.com'),
    ("dipendenti", '"{n}" agenzia opinioni lavoratori'),
    ("notizie", '"{n}" agenzia truffa'),
    ("notizie", '"{n}" stipendi non pagati'),
    ("notizie", '"{n}" denuncia'),
    ("community", '"{n}" agenzia forum lavoro'),
]


def engine_key(engine: SearchBackend) -> str:
    """Nome del motore in `ctx.blocked`: un blocco vale per tutta l'indagine. ddgs è uno solo, che lo usi l'azienda
    (senza chiavi Tavily o Brave) o la persona."""
    name = "ddgs" if isinstance(engine, DdgsBackend) else type(engine).__name__.lower()
    return f"{name}.motore"


def run_queries(engine: SearchBackend, queries: list[Query], ctx: CollectContext, *, label: str,
                skip_domain: str | None = None) -> tuple[list[Evidence], list[SourceStatus]]:
    """Domande in ordine finché c'è tempo e il motore risponde; un risultato per URL. Stato `motore`: `letta`,
    `vuota` (nessun risultato: non è un blocco), `errore` o `bloccata` (limite di richieste o 2 errori di fila)."""
    key = engine_key(engine)
    if key in ctx.blocked:
        return [], [SourceStatus(site="motore", status="bloccata", detail=ctx.blocked.reason(key))]
    guard = EngineGuard()
    found: list[Evidence] = []
    seen: set[str] = set()
    outcomes: list[str] = []
    for i, (category, query) in enumerate(queries, 1):
        if ctx.expired() or guard.stopped:
            break
        ctx.report(f"{label} ({i}/{len(queries)})")
        results = engine.search(query, max_results=PER_QUERY)
        outcomes.append(guard.check(engine.last_error, len(results)))
        for r in results:
            try:
                host = host_of(r.url)
                if r.url in seen or (skip_domain and (host == skip_domain or host.endswith("." + skip_domain))):
                    continue  # il sito dell'azienda non è una recensione
                seen.add(r.url)
                if (ev := evidence(category, r.url, r.title, r.snippet)) is not None:
                    found.append(ev)
            except ValueError:  # URL malformato (es. «http://[x»): si salta solo quel risultato
                continue
    if (status := guard.status()) is not None:
        ctx.blocked.add(key, status.detail)  # vale per i soggetti seguenti della stessa indagine
        return found, [status]
    if not outcomes:
        return found, []
    if "letta" in outcomes or "vuota" in outcomes:
        return found, [SourceStatus(site="motore", status="letta" if "letta" in outcomes else "vuota")]
    return found, [SourceStatus(site="motore", status="errore", detail="il motore non risponde")]


class SearchCollector:
    """Estratti dei motori per azienda (max 14 domande) e agenzia (max 8), divisi per categoria (§5)."""

    name = "motori"

    def collect(self, subject: Subject, ctx: CollectContext) -> tuple[list[Evidence], list[SourceStatus]]:
        name = query_name(subject.name)
        if subject.kind not in ("azienda", "agenzia") or not name:
            return [], []
        templates = COMPANY if subject.kind == "azienda" else AGENCY
        domain = (subject.domain or "").lower().removeprefix("www.") or None
        queries = [(c, q.format(n=name)) for c, q in templates]
        if domain and subject.kind == "azienda":  # una domanda sul sito, al posto delle «recensioni clienti»
            queries[4] = ("clienti", f'"{domain}" recensioni')
        try:
            return run_queries(ctx.search, queries[: SEARCH_CAPS[subject.kind]], ctx, label="Cerco nei motori",
                               skip_domain=domain)
        except Exception:  # noqa: BLE001 - contratto: mai eccezioni fuori dal raccoglitore
            return [], [SourceStatus(site="motore", status="errore", detail="ricerca non riuscita")]
