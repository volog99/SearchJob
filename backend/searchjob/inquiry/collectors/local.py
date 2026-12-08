"""Segnali locali dell'annuncio (spec §4.2, §5 «Annuncio»): etichette di età e qualità (`jobs/staleness.py`) e
segnali di truffa (`jobs/scam.py`) già calcolati e salvati in `JobMatch`, mai ricalcolati. Nessuna rete.

Non è un raccoglitore di `COLLECTORS`: i segnali sono dell'**annuncio**, non del soggetto, e la cache per soggetto
li porterebbe su un altro annuncio della stessa azienda. Il servizio li aggiunge a ogni indagine con
`local_evidence(session, job)`."""

from sqlmodel import Session

from searchjob.inquiry.collectors.common import clean
from searchjob.inquiry.types import Evidence
from searchjob.jobs import AGE_KINDS, QUALITY_KINDS
from searchjob.jobs.models import Job, JobMatch

SITE = "annuncio"
LABEL_TITLE = "Segnale dell'annuncio"
SCAM_TITLE = "Segnale di possibile truffa"


def _url(job: Job) -> str | None:
    data = job.data if isinstance(job.data, dict) else {}
    return next((u for u in (job.url, data.get("url"), data.get("apply_url")) if isinstance(u, str) and u), None)


def signals(job: Job, match: JobMatch | None) -> list[Evidence]:
    """Prove `annuncio` (`match="certa"`) dalle etichette e dai segnali salvati; nessuna etichetta = nessuna prova."""
    if match is None:
        return []
    url, kinds = _url(job), set(AGE_KINDS) | set(QUALITY_KINDS)
    texts: list[tuple[str, str]] = []
    for label in match.labels or []:
        if isinstance(label, dict) and label.get("kind") in kinds and label.get("text"):
            help_text = label.get("help")
            texts.append((LABEL_TITLE, f"{label['text']}: {help_text}" if help_text else str(label["text"])))
    texts += [(SCAM_TITLE, flag) for flag in match.scam_flags or [] if isinstance(flag, str) and flag]
    out: list[Evidence] = []
    seen: set[str] = set()
    for title, text in texts:
        excerpt = clean(text)
        if excerpt and excerpt not in seen:
            seen.add(excerpt)
            out.append(Evidence(category="annuncio", site=SITE, url=url, title=title, excerpt=excerpt,
                                match="certa"))
    return out


def local_evidence(session: Session, job: Job) -> list[Evidence]:
    """Segnali locali dell'annuncio per il profilo che lo possiede (`JobMatch` ha per chiave l'annuncio)."""
    match = session.get(JobMatch, job.id)
    return signals(job, match if match is not None and match.profile_id == job.profile_id else None)
