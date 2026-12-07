"""Competenze ESCO citate negli annunci e quante il profilo ne ha (spec funzioni utili §2.3), tutto in locale.

Frase → vettore model2vec → coseno con le etichette ESCO. I vettori delle etichette si calcolano una volta in
background e stanno in `data/esco/vectors/<impronta dei file>/`. Senza file ESCO o senza modello: lista vuota.
Idea (non il codice) da esco-skill-extractor e Nesta ojd_daps_skills, entrambi MIT."""

import hashlib
import json
import re
import shutil
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import numpy as np
import yaml
from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.affinity import model
from searchjob.core import task_labels, tasks
from searchjob.jobs import esco
from searchjob.jobs.clean import posting_for_ai
from searchjob.jobs.models import Job
from searchjob.profiles import Sheet

CONFIG = Path(__file__).parent / "data" / "competenze.yaml"
KIND = "affinita.competenze"
DAYS = 60
MAX_ITEMS = 12
MAX_PHRASES = 80  # frasi lette per annuncio
MAX_INLINE = 40  # annunci nuovi letti mentre l'utente aspetta; di più vanno in background
MAX_CACHED = 20_000
RETRY_AFTER = timedelta(hours=1)
_SPLIT = re.compile(r"[\n;,•·]|\.(?=\s|$)|:(?=\s)")

NO_ESCO = ("Per le competenze richieste serve la classificazione europea ESCO in italiano, che resta sul PC: "
           "scarica lo zip CSV da esco.ec.europa.eu (guida di avvio, sezione ESCO).")
NO_MODEL = "Per le competenze richieste serve il modello locale: scaricalo da Impostazioni, sezione Valutazione."
PREPARING = "Sto preparando le competenze sul tuo PC: la prima volta ci vuole qualche minuto."
FAILED = "Non sono riuscito a preparare le competenze. Riprovo tra un'ora."
NO_ADS = "Nessun annuncio raccolto negli ultimi 60 giorni: fai una ricerca e torna qui."
NONE_FOUND = "Negli annunci raccolti non ho riconosciuto competenze."


class SkillHit(BaseModel):
    uri: str
    label: str
    score: float


class SkillDemand(BaseModel):
    uri: str
    label: str
    count: int  # annunci che la citano
    have: bool
    course_query: str  # la «lacuna» che `courses.search` già usa
    score: float = 0.0  # somiglianza migliore trovata


class SkillDemandView(BaseModel):
    status: Literal["ok", "no_esco", "no_model", "preparing", "error"]
    message: str = ""
    items: list[SkillDemand] = []


_cache: dict[tuple[str, str], dict[str, float]] = {}  # (impronta, testo dell'annuncio) → competenze


def clear_cache() -> None:
    _cache.clear()
    _load.cache_clear()


@lru_cache
def _config() -> dict[str, Any]:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def threshold() -> float:
    return float(_config()["soglia"])


def _folder(fingerprint: str) -> Path:
    return esco.ESCO_DIR / "vectors" / fingerprint


def _possible() -> bool:
    return bool(esco.skills_fingerprint()) and model.available()


def _ready() -> str | None:
    """Impronta dei file ESCO se si può leggere subito (modello presente e vettori calcolati)."""
    fp = esco.skills_fingerprint()
    return fp if fp and model.available() and (_folder(fp) / "labels.json").exists() else None


def build_vectors() -> int:
    """Vettori di tutte le etichette (principali e sinonimi); la cartella compare solo quando è completa."""
    fp = esco.skills_fingerprint()
    if not fp or not model.available():
        return 0
    rows = esco.skill_labels()
    if not rows:
        return 0
    if (_folder(fp) / "labels.json").exists():
        return len(rows)
    chunks = []
    for start in range(0, len(rows), 1024):
        tasks.report(5 + 80 * start // len(rows), "Preparo le competenze ESCO sul PC")
        chunks.append(model.encode([label for _, _, label in rows[start:start + 1024]]))
    tmp = esco.ESCO_DIR / "vectors" / f".tmp-{uuid.uuid4().hex}"
    tmp.mkdir(parents=True)
    try:
        np.save(tmp / "vectors.npy", np.concatenate(chunks))
        names = [[uri, preferred] for uri, preferred, _ in rows]
        (tmp / "labels.json").write_text(json.dumps(names, ensure_ascii=False), encoding="utf-8")
        shutil.rmtree(_folder(fp), ignore_errors=True)
        tmp.rename(_folder(fp))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for old in (esco.ESCO_DIR / "vectors").iterdir():  # vettori di file ESCO precedenti
        if old.name != fp and not old.name.startswith(".tmp-"):
            shutil.rmtree(old, ignore_errors=True)
    return len(rows)


@lru_cache(maxsize=1)
def _load(folder: Path) -> tuple[np.ndarray, list[list[str]]]:
    names = json.loads((folder / "labels.json").read_text(encoding="utf-8"))
    # in memoria, non mappato: su Windows un file mappato non si cancella quando i file ESCO cambiano
    return np.load(folder / "vectors.npy"), names


def _phrases(text: str) -> list[str]:
    parts = (" ".join(p.split()).strip(" -*") for p in _SPLIT.split(text))
    return list(dict.fromkeys(p for p in parts if len(p) >= 3))[:MAX_PHRASES]


def _match(fp: str, texts: list[str]) -> list[dict[str, float]]:
    """Per ogni testo: competenza → somiglianza migliore, sopra soglia (poche per frase)."""
    vectors, names = _load(_folder(fp))
    groups = [_phrases(t) for t in texts]
    unique = list(dict.fromkeys(p for g in groups for p in g))
    minimum, per_phrase = threshold() - 1e-6, int(_config()["per_frase"])
    found: dict[str, dict[str, float]] = {}
    for start in range(0, len(unique), 128):
        chunk = unique[start:start + 128]
        for phrase, row in zip(chunk, model.encode(chunk) @ vectors.T, strict=True):
            best: dict[str, float] = {}
            above = np.nonzero(row >= minimum)[0]
            for i in above[np.argsort(-row[above], kind="stable")]:
                best.setdefault(names[i][0], round(float(row[i]), 3))
                if len(best) == per_phrase:
                    break
            found[phrase] = best
    out = []
    for group in groups:
        merged: dict[str, float] = {}
        for phrase in group:
            for uri, score in found[phrase].items():
                merged[uri] = max(score, merged.get(uri, 0.0))
        out.append(merged)
    return out


def _labels(fp: str) -> dict[str, str]:
    return dict(_load(_folder(fp))[1])


def skills_in(text: str) -> list[SkillHit]:
    """Competenze citate nel testo, dalla più somigliante. Se i vettori mancano li mette in preparazione."""
    fp = _ready()
    if fp is None:
        if _possible():
            _prepare({})
        return []
    labels = _labels(fp)
    hits = _match(fp, [text or ""])[0]
    return [SkillHit(uri=u, label=labels[u], score=s) for u, s in sorted(hits.items(), key=lambda x: -x[1])]


def _job_texts(session: Session, profile: Any, days: int) -> list[str]:
    since = datetime.now(UTC) - timedelta(days=days)
    jobs = session.exec(select(Job).where(Job.profile_id == profile.id, Job.created_at >= since)).all()
    texts = []
    for job in jobs:
        posting = posting_for_ai(job.data or {})
        text = "\n".join([*(posting.get("requirements") or []), posting.get("description") or ""]).strip()
        if text:
            texts.append(text)
    return texts


def _key(fp: str, text: str) -> tuple[str, str]:
    return fp, hashlib.sha256(text.encode()).hexdigest()


def _read_ads(fp: str, texts: list[str]) -> list[dict[str, float]]:
    todo = list(dict.fromkeys(t for t in texts if _key(fp, t) not in _cache))
    fresh = dict(zip(todo, _match(fp, todo), strict=True))
    out = [fresh[t] if t in fresh else _cache[_key(fp, t)] for t in texts]
    if len(_cache) + len(fresh) > MAX_CACHED:
        _cache.clear()
    _cache.update({_key(fp, t): hits for t, hits in fresh.items()})
    return out


def _owned(fp: str, profile: Any) -> set[str]:
    sheet = Sheet.model_validate(profile.sheet or {})
    names = [*(n for s in sheet.skills for n in [s.name, *s.keywords]),
             *(c.name for c in sheet.certificates), *(a.nome for a in sheet.attestati)]
    return {uri for hits in _match(fp, [n for n in names if n]) for uri in hits}


def skill_demand(session: Session, profile: Any, days: int = DAYS) -> list[SkillDemand]:
    """Competenze più richieste negli annunci raccolti per il profilo, con ciò che il profilo ha già."""
    fp = _ready()
    if fp is None:
        if _possible():
            _prepare({"profile_id": str(profile.id), "days": days})
        return []
    ads = _read_ads(fp, _job_texts(session, profile, days))
    counts: Counter[str] = Counter(uri for hits in ads for uri in hits)
    if not counts:
        return []
    labels, owned = _labels(fp), _owned(fp, profile)
    ordered = sorted(counts, key=lambda u: (-counts[u], labels[u].lower()))[:MAX_ITEMS]
    return [SkillDemand(uri=u, label=labels[u], count=counts[u], have=u in owned, course_query=labels[u][:120],
                        score=max(hits.get(u, 0.0) for hits in ads)) for u in ordered]


def _last_task() -> tasks.Task | None:
    with Session(tasks._engine()) as s:
        return s.exec(select(tasks.Task).where(tasks.Task.kind == KIND)
                      .order_by(col(tasks.Task.created_at).desc())).first()


def _prepare(payload: dict[str, Any]) -> bool:
    """Mette in coda la preparazione (una sola alla volta); `False` se è appena fallita."""
    last = _last_task()
    if last is not None and last.status in ("queued", "running"):
        return True
    if last is not None and last.status == "error":
        updated = last.updated_at if last.updated_at.tzinfo else last.updated_at.replace(tzinfo=UTC)
        if datetime.now(UTC) - updated < RETRY_AFTER:
            return False
    tasks.submit(KIND, payload)
    return True


def demand_view(session: Session, profile: Any) -> SkillDemandView:
    """Per la pagina: lo stato detto all'utente, senza farlo aspettare su letture lunghe."""
    if not esco.skills_fingerprint():
        return SkillDemandView(status="no_esco", message=NO_ESCO)
    if not model.available():
        return SkillDemandView(status="no_model", message=NO_MODEL)
    texts = _job_texts(session, profile, DAYS)
    if not texts:
        return SkillDemandView(status="ok", message=NO_ADS)
    fp = _ready()
    if fp is None or len({t for t in texts if _key(fp, t) not in _cache}) > MAX_INLINE:
        if _prepare({"profile_id": str(profile.id), "days": DAYS}):
            return SkillDemandView(status="preparing", message=PREPARING)
        return SkillDemandView(status="error", message=FAILED)
    items = skill_demand(session, profile)
    return SkillDemandView(status="ok", message="" if items else NONE_FOUND, items=items)


def run_prepare(payload: dict[str, Any]) -> dict[str, Any]:
    """Task «affinita.competenze»: vettori ESCO e lettura degli annunci del profilo, senza rete."""
    from searchjob.profiles.models import Profile

    labels = build_vectors()
    fp = _ready()
    if fp and payload.get("profile_id"):
        with Session(tasks._engine()) as session:
            profile = session.get(Profile, uuid.UUID(payload["profile_id"]))
            if profile is not None:
                tasks.report(90, "Leggo le competenze negli annunci")
                _read_ads(fp, _job_texts(session, profile, int(payload.get("days") or DAYS)))
    return {"labels": labels}


task_labels.LABELS[KIND] = "Preparazione delle competenze richieste"
tasks.register(KIND, run_prepare, lane="background")
