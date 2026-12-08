"""Proposte dai risultati (spec Analisi dei risultati §4): calcolate in locale, mai dall'AI.

Ogni proposta porta il dato che la giustifica; «Applica» salva il valore precedente e «Annulla» lo
rimette. Si passa solo dalle interfacce pubbliche delle impostazioni e delle fonti. Sotto le 15
candidature contate non si propone nulla."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session, select

from searchjob.applications.models import Application
from searchjob.insights.experiments import catalog
from searchjob.insights.metrics import _band, outcome, sent_applications, soglie
from searchjob.insights.models import Experiment, InsightProposal
from searchjob.insights.stats import prob_better
from searchjob.jobs import vote_from_score
from searchjob.jobs.models import Job, JobMatch, Source
from searchjob.settings.service import get_settings, update_settings

MIN_N: int = soglie()["min_n"]
BAND_FLOOR = {"70–79": 80, "80–89": 90, "sotto 70": 70}
BAND_ORDER = ["sotto 70", "70–79", "80–89", "90+"]


def _known(session: Session, profile: Any) -> set[tuple[str, str]]:
    rows = session.exec(select(InsightProposal).where(InsightProposal.profile_id == profile.id))
    return {(p.kind, p.target) for p in rows if p.status != "scartata"}


def _counted(session: Session, profile: Any, now: datetime) -> list[tuple[Application, Job, Any]]:
    out = []
    for app in sent_applications(session, profile, None):
        result = outcome(session, app, now)
        job = session.get(Job, app.job_id)
        if result.counted and job is not None:
            out.append((app, job, result))
    return out


def _experiments(session: Session) -> list[InsightProposal]:
    out = []
    for exp in catalog():
        row = session.get(Experiment, exp.key)
        if row is None or row.status != "done" or not (row.result or "").startswith("winner:"):
            continue
        variant = exp.variants[row.result.split(":")[1]]  # type: ignore[union-attr]
        kind = "fascia" if exp.key == "fascia" else "variante"
        out.append(InsightProposal(profile_id=None, kind=kind, target=exp.key,  # type: ignore[arg-type]
                            evidence={"esperimento": exp.nome, "vincitrice": variant.label},
                            new_value={"esperimento": exp.key, "param": variant.param}))
    return out


def _sources(session: Session, rows: list) -> list[InsightProposal]:
    by_source: dict[Any, list] = {}
    for _app, job, result in rows:
        if job.source_id is not None:
            by_source.setdefault(job.source_id, []).append(result)
    out = []
    for source_id, results in by_source.items():
        source = session.get(Source, source_id)
        if source is None or source.status == "disattiva" or len(results) < MIN_N or any(r.positive for r in results):
            continue
        out.append(InsightProposal(profile_id=None, kind="disattiva_fonte", target=str(source_id),  # type: ignore[arg-type]
                            evidence={"fonte": source.name or source.kind, "candidature": len(results), "positive": 0},
                            new_value={"status": "disattiva"}))
    return out


def _threshold(session: Session, rows: list) -> list[InsightProposal]:
    bands: dict[str, list] = {}
    for _app, job, result in rows:
        match = session.get(JobMatch, job.id)
        bands.setdefault(_band(match.score if match else None), []).append(result)
    current = get_settings(session).score_threshold
    for band in BAND_ORDER[:-1]:
        low = bands.get(band) or []
        higher = [r for b in BAND_ORDER[BAND_ORDER.index(band) + 1:] for r in bands.get(b) or []]
        if len(low) < MIN_N or len(higher) < MIN_N or vote_from_score(BAND_FLOOR[band]) <= current:
            continue
        a = (sum(r.positive for r in low), len(low))
        b = (sum(r.positive for r in higher), len(higher))
        if (p := prob_better(a, b)) >= 0.9:
            return [InsightProposal(profile_id=None, kind="soglia", target="score_threshold",  # type: ignore[arg-type]
                             evidence={"fascia": band, "positive_fascia": a[0], "candidature_fascia": a[1],
                                       "positive_superiori": b[0], "candidature_superiori": b[1],
                                       "probabilita": round(p, 3)},
                             new_value={"score_threshold": vote_from_score(BAND_FLOOR[band])})]
    return []


def generate(session: Session, profile: Any, *, now: datetime | None = None) -> list[InsightProposal]:
    """Nuove proposte (non ripete quelle già fatte, applicate o ignorate)."""
    rows = _counted(session, profile, now or datetime.now(UTC))
    if len(rows) < MIN_N:
        return []
    known = _known(session, profile)
    fresh = [p for p in _experiments(session) + _sources(session, rows) + _threshold(session, rows)
             if (p.kind, p.target) not in known]
    for p in fresh:
        p.profile_id = profile.id
        session.add(p)
    session.commit()
    for p in fresh:
        session.refresh(p)
    return fresh


def _discard(session: Session, proposal: InsightProposal) -> bool:
    proposal.status = "scartata"
    session.add(proposal)
    session.commit()
    return False


def apply(session: Session, proposal: InsightProposal) -> bool:
    if proposal.status != "new":  # doppio clic: il valore da ripristinare resta quello di prima
        return False
    cfg = get_settings(session)
    if proposal.kind == "disattiva_fonte":
        source = session.get(Source, uuid.UUID(proposal.target))
        if source is None:
            return _discard(session, proposal)  # la fonte non esiste più
        proposal.previous_value = {"status": source.status}
        source.status = "disattiva"
        session.add(source)
    elif proposal.kind == "soglia":
        proposal.previous_value = {"score_threshold": cfg.score_threshold}
        update_settings(session, dict(proposal.new_value))
    elif proposal.kind == "variante":
        value = proposal.new_value
        proposal.previous_value = {"esperimento": value["esperimento"],
                                   "param": (cfg.default_variants or {}).get(value["esperimento"])}
        update_settings(session, {"default_variants": {**(cfg.default_variants or {}), value["esperimento"]: value["param"]}})
    elif proposal.kind == "fascia":
        proposal.previous_value = {"default_send_window": cfg.default_send_window}
        update_settings(session, {"default_send_window": proposal.new_value["param"]})
    proposal.status = "applied"
    session.add(proposal)
    session.commit()
    return True


def revert(session: Session, proposal: InsightProposal) -> bool:
    """«Annulla»: rimette esattamente il valore salvato prima di «Applica»."""
    if proposal.status != "applied" or proposal.previous_value is None:
        return False
    if proposal.kind == "disattiva_fonte":
        source = session.get(Source, uuid.UUID(proposal.target))
        if source is None:
            return _discard(session, proposal)
        source.status = proposal.previous_value["status"]
        session.add(source)
    elif proposal.kind == "variante" and "esperimento" in proposal.previous_value:
        variants = dict(get_settings(session).default_variants or {})  # solo la sua chiave, le altre restano
        key, param = proposal.previous_value["esperimento"], proposal.previous_value["param"]
        if param is None:
            variants.pop(key, None)
        else:
            variants[key] = param
        update_settings(session, {"default_variants": variants})
    else:
        update_settings(session, dict(proposal.previous_value))
    proposal.status = "reverted"
    session.add(proposal)
    session.commit()
    return True


def ignore(session: Session, proposal: InsightProposal) -> None:
    proposal.status = "ignored"
    session.add(proposal)
    session.commit()
