"""Il selezionatore (spec §5, §7 «Persona»): solo ruolo professionale e solo con `ctx.search_person` (ddgs).

Ogni domanda contiene un termine professionale; le prove passano subito da `relevance.screen` (social, elenchi,
vita privata, nome senza `employer` né parole del reclutamento): ciò che è privato non si salva nemmeno."""

from searchjob.inquiry.collectors.common import query_name
from searchjob.inquiry.collectors.search import Query, run_queries
from searchjob.inquiry.policy import SEARCH_CAPS
from searchjob.inquiry.relevance import screen
from searchjob.inquiry.types import CollectContext, Evidence, SourceStatus, Subject


def person_queries(subject: Subject) -> list[Query]:
    name = " ".join(subject.name.replace('"', " ").split())[:100]
    employer = query_name(subject.employer)
    queries: list[Query] = [("community", f'"{name}" recruiter')]
    if employer:
        queries.append(("community", f'"{name}" "{employer}"'))
    queries += [("notizie", f'"{name}" truffa colloquio'), ("community", f'"{name}" selezione del personale'),
                ("dipendenti", f'"{name}" colloquio di lavoro opinioni')]
    return queries[: SEARCH_CAPS["persona"]]


class PersonCollector:
    name = "persona"

    def collect(self, subject: Subject, ctx: CollectContext) -> tuple[list[Evidence], list[SourceStatus]]:
        if subject.kind != "persona" or not subject.name.strip():
            return [], []
        try:
            found, statuses = run_queries(ctx.search_person, person_queries(subject), ctx,
                                          label="Cerco il selezionatore")
        except Exception:  # noqa: BLE001 - contratto: mai eccezioni fuori dal raccoglitore
            return [], [SourceStatus(site="motore", status="errore", detail="ricerca non riuscita")]
        return screen(subject, found), statuses
