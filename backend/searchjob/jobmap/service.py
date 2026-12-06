"""Punti della mappa: annunci al centro del loro comune, aziende alle loro coordinate (o al centro del comune).

Nessuna richiesta di rete e nessun dato al cloud: comuni da `data-static/comuni.json`, minuti dalla cache del
tragitto. Annunci senza luogo, da remoto o con un comune non riconosciuto restano fuori dalla mappa.
"""

from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, select

from searchjob.commute.service import is_remote, minutes_to, place_of
from searchjob.companies.models import Company
from searchjob.jobs.models import Job, JobPosting


class MapPoint(BaseModel):
    id: str
    lat: float
    lon: float
    # nome del comune riconosciuto; per un'azienda con coordinate proprie e comune non riconosciuto, il testo
    # scritto nella scheda (anche vuoto)
    place: str
    minutes: int | None = None  # tempo di tragitto già calcolato; None = non calcolato
    name: str | None = None  # solo per le aziende


class MapOut(BaseModel):
    jobs: list[MapPoint]
    companies: list[MapPoint]


def _job_points(session: Session, profile: Any) -> list[MapPoint]:
    jobs = session.exec(select(Job).where(Job.profile_id == profile.id, Job.source != "spontanea", Job.source != "fuori")).all()
    places: dict[str, tuple[str, float, float]] = {}
    names: dict[str, str | None] = {}  # testo originale: «Castro (LE)» tiene la sigla per gli omonimi
    for job in jobs:
        posting = JobPosting.model_validate(job.data or {})
        name = posting.comune or posting.location
        place = None if is_remote(posting) else place_of(name)
        if place:
            places[str(job.id)], names[str(job.id)] = place, name
    minutes = minutes_to(session, profile, names)
    return [MapPoint(id=k, place=n, lat=lat, lon=lon, minutes=minutes.get(k)) for k, (n, lat, lon) in places.items()]


def _company_points(session: Session, profile: Any) -> list[MapPoint]:
    out: list[MapPoint] = []
    names: dict[str, str | None] = {}
    for c in session.exec(select(Company).where(Company.profile_id == profile.id)).all():
        center = place_of(c.municipality)
        if c.lat is not None and c.lon is not None:
            out.append(MapPoint(id=str(c.id), name=c.name, lat=c.lat, lon=c.lon,
                                place=center[0] if center else (c.municipality or "")))
        elif center:
            out.append(MapPoint(id=str(c.id), name=c.name, place=center[0], lat=center[1], lon=center[2]))
        names[str(c.id)] = c.municipality
    minutes = minutes_to(session, profile, {p.id: names.get(p.id) for p in out})
    return [p.model_copy(update={"minutes": minutes.get(p.id)}) for p in out]


def map_points(session: Session, profile: Any) -> MapOut:
    return MapOut(jobs=_job_points(session, profile), companies=_company_points(session, profile))
