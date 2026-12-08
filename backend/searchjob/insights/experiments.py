# fnv1a32, gbhash e chooseVariation adattati da growthbook-python 1.4.0 (MIT), growthbook/core.py.
"""Esperimenti A/B (spec Analisi dei risultati §3.2): un solo esperimento attivo, variante 50/50 assegnata
in modo ripetibile; una variante cambiata a mano esce dall'esperimento. A fine esperimento si passa al
successivo del catalogo."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from sqlmodel import Session, select

from searchjob.applications.models import Application
from searchjob.insights.metrics import outcome
from searchjob.insights.models import ApplicationVariant, Experiment
from searchjob.insights.stats import decide
from searchjob.settings.service import get_settings

DATA = Path(__file__).parent / "data" / "experiments.yaml"
SEED = "searchjob"
RANGES = [(0.0, 0.5), (0.5, 1.0)]


@dataclass(frozen=True)
class VariantDef:
    label: str
    param: str


@dataclass(frozen=True)
class ExperimentDef:
    key: str
    nome: str
    variants: dict[str, VariantDef]


@dataclass(frozen=True)
class Variant:
    experiment: str
    variant: str
    label: str
    param: str


@lru_cache(maxsize=1)
def catalog() -> list[ExperimentDef]:
    data = yaml.safe_load(DATA.read_text(encoding="utf-8"))
    return [ExperimentDef(key, item["nome"], {v: VariantDef(**item[v]) for v in ("A", "B")})
            for key, item in data.items()]


def fnv1a32(text: str) -> int:
    hval, prime = 0x811C9DC5, 0x01000193
    for ch in text:
        hval = ((hval ^ ord(ch)) * prime) % 2**32
    return hval


def gbhash(seed: str, value: str) -> float:
    """Versione 2 dell'hash di GrowthBook: numero in [0, 1) uniforme e ripetibile."""
    return (fnv1a32(str(fnv1a32(seed + value))) % 10000) / 10000


def choose_variation(n: float, ranges: list[tuple[float, float]]) -> int:
    return next((i for i, (lo, hi) in enumerate(ranges) if lo <= n < hi), -1)


def active_experiment(session: Session, *, create: bool = True) -> ExperimentDef | None:
    """Il primo esperimento del catalogo non concluso (e non in pausa); i record si creano al bisogno.
    Con `create=False` (rotte GET) non scrive: un record che manca vale come attivo."""
    for exp in catalog():
        row = session.get(Experiment, exp.key)
        if row is None:
            if create:
                session.add(Experiment(key=exp.key))
                session.commit()
            return exp
        if row.status == "active":
            return exp
        if row.status == "paused":
            return None
    return None


FORM_EXPERIMENTS = ("lettera", "cv_sommario", "cv_colonne")  # nel modulo non c'è l'oggetto dell'email


def assign(session: Session, app: Application, *, seed: str | None = None,
           only: tuple[str, ...] | None = None) -> Variant | None:
    """`only`: si assegna solo se l'esperimento attivo è tra questi (quelli che il percorso applica davvero)."""
    if not get_settings(session).experiments_enabled:
        return None
    exp = active_experiment(session)
    if exp is None or (only is not None and exp.key not in only) or exp.key == "fascia":  # la fascia vale solo per la coda delle spontanee (modalità C)
        return None
    existing = session.get(ApplicationVariant, app.id)
    if existing is not None and existing.experiment != exp.key:
        return None  # assegnata a un esperimento ormai chiuso: niente varianti di quello attivo
    if existing is not None:
        v = exp.variants.get(existing.variant)
        return Variant(existing.experiment, existing.variant, v.label, v.param) if v and not existing.overridden else None
    letter = "AB"[max(0, choose_variation(gbhash(seed or SEED, f"{exp.key}:{app.id}"), RANGES))]
    session.add(ApplicationVariant(application_id=app.id, experiment=exp.key, variant=letter))
    session.commit()
    chosen = exp.variants[letter]
    return Variant(exp.key, letter, chosen.label, chosen.param)


def override(session: Session, app: Application, variant: str) -> None:
    """Variante cambiata a mano: la candidatura resta valida ma esce dall'esperimento."""
    row = session.get(ApplicationVariant, app.id)
    if row is not None:
        row.variant, row.overridden = variant, True
        session.add(row)
        session.commit()


def counts(session: Session, _profile: Any, key: str, now: datetime) -> dict[str, tuple[int, int]]:
    """(risposte positive, candidature contate) per variante, esclusi i cambi manuali, su tutti i profili:
    l'esperimento è unico per l'app, quindi si chiude con tutti i dati e non con quelli di un profilo."""
    out = {"A": [0, 0], "B": [0, 0]}
    rows = session.exec(select(ApplicationVariant, Application)
                        .join(Application, Application.id == ApplicationVariant.application_id)  # type: ignore[arg-type]
                        .where(ApplicationVariant.experiment == key,  # l'esperimento è globale: tutti i profili
                               ApplicationVariant.overridden == False))  # noqa: E712
    for variant, app in rows:
        result = outcome(session, app, now)
        if result.counted and variant.variant in out:
            out[variant.variant][0] += int(result.positive)
            out[variant.variant][1] += 1
    return {k: (v[0], v[1]) for k, v in out.items()}


def advance(session: Session, profile: Any, *, now: datetime | None = None) -> str | None:
    """Controlla l'esperimento attivo e lo chiude se c'è un vincitore o se ha raggiunto il tetto."""
    now = now or datetime.now(UTC)
    exp = active_experiment(session)
    if exp is None:
        return None
    cfg = get_settings(session)
    c = counts(session, profile, exp.key, now)
    verdict = decide(c["A"], c["B"], cfg.exp_min_n, cfg.exp_threshold / 100, cfg.exp_cap)
    if verdict.startswith("winner") or verdict == "no_difference":
        row = session.get(Experiment, exp.key)
        assert row is not None
        row.status, row.result, row.ended_at = "done", verdict, now
        session.add(row)
        session.commit()
    return verdict


def send_window(param: str, now: datetime) -> datetime:
    """Prossimo orario nella fascia dell'esperimento «fascia» (mattina 9–12, pomeriggio 14–17)."""
    from zoneinfo import ZoneInfo

    start, end = (9, 12) if param == "mattina" else (14, 17)
    local = now.astimezone(ZoneInfo("Europe/Rome"))  # le fasce sono in ora italiana
    if start <= local.hour < end:
        return now
    day = local if local.hour < start else local + timedelta(days=1)
    return day.replace(hour=start, minute=0, second=0, microsecond=0).astimezone(now.tzinfo or UTC)


def param_for(session: Session, variant: Variant | None, key: str) -> str | None:
    """Parametro da usare per un elemento: quello dell'esperimento in corso, altrimenti la variante vincente
    applicata da una proposta, altrimenti nessuno."""
    if variant is not None and variant.experiment == key:
        return variant.param
    return (get_settings(session).default_variants or {}).get(key)
