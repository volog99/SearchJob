"""Competenze ESCO citate negli annunci e quante il profilo ne ha (spec funzioni utili §2.3), tutto in locale.

Frase → vettore model2vec → coseno con le etichette ESCO. I vettori delle etichette si calcolano una volta in
background e stanno in `data/esco/vectors/<impronta dei file>/`. Senza file ESCO o senza modello: lista vuota.
Idea (non il codice) da esco-skill-extractor e Nesta ojd_daps_skills, entrambi MIT."""

import hashlib
import json
import os
import re
import shutil
import threading
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import numpy as np
import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.affinity import model
from searchjob.core import task_labels, tasks
from searchjob.jobs import esco
from searchjob.jobs.clean import posting_for_ai
from searchjob.jobs.models import Job
from searchjob.jobs.occupation import occupation
from searchjob.jobs.related_roles import candidate_roles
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
FAILED = "Non sono riuscito a preparare le competenze."
BAD_ESCO = ("Il file delle competenze ESCO non si legge: scarica di nuovo lo zip in formato CSV, lingua italiano "
            "(guida di avvio, sezione ESCO).")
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
    status: Literal["ok", "no_esco", "no_model", "todo", "preparing", "error"]
    message: str = ""
    items: list[SkillDemand] = []
    all_ads: bool = False  # nessun annuncio della mansione del profilo: contati tutti


_lock = threading.Lock()  # annunci già letti: richiesta e lavoro in background li aggiornano insieme


def clear_cache() -> None:
    """Toglie dalla memoria vettori e annunci letti (restano su disco)."""
    _load.cache_clear()
    _stored.cache_clear()


@lru_cache
def _config() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    return data


def threshold() -> float:
    return float(_config()["soglia"])


def _folder(fingerprint: str) -> Path:
    return esco.ESCO_DIR / "vectors" / fingerprint


@lru_cache(maxsize=4)
def _has_labels(_fingerprint: str) -> bool:
    return bool(esco.skill_labels())


def _possible() -> bool:
    fp = esco.skills_fingerprint()
    return bool(fp) and _has_labels(fp) and model.available()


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


def _ad_text(job: Job) -> str:
    posting = posting_for_ai(job.data or {})
    return "\n".join([*(posting.get("requirements") or []), posting.get("description") or ""]).strip()


def _job_texts(session: Session, profile: Any, days: int) -> tuple[list[str], bool]:
    """Testi degli annunci della mansione del profilo; se non ce ne sono, di tutti (e `True`)."""
    since = datetime.now(UTC) - timedelta(days=days)
    jobs = session.exec(select(Job).where(Job.profile_id == profile.id, Job.created_at >= since)).all()
    wanted = {uri for name in candidate_roles(profile) if (uri := occupation(name)[0])}
    mine = [text for job in jobs if job.occupation_code in wanted and (text := _ad_text(job))]
    if mine:
        return mine, False
    return [text for job in jobs if (text := _ad_text(job))], True


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _ads_file(fp: str) -> Path:
    """Annunci già letti, accanto ai vettori: solo impronte dei testi, URI e punteggi."""
    return _folder(fp) / f"annunci-{threshold()}-{_config()['per_frase']}.json"


@lru_cache(maxsize=1)
def _stored(path: Path) -> dict[str, dict[str, float]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(path: Path, data: dict[str, dict[str, float]]) -> None:
    tmp = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_text(json.dumps(data), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:  # solo una cache: la volta dopo si rilegge
        tmp.unlink(missing_ok=True)


def _read_ads(fp: str, texts: list[str]) -> list[dict[str, float]]:
    path = _ads_file(fp)
    keys = [_digest(t) for t in texts]
    with _lock:
        known = _stored(path)
        found = {k: known[k] for k in keys if k in known}
    todo = {k: t for k, t in zip(keys, texts, strict=True) if k not in found}
    if todo:
        fresh = dict(zip(todo, _match(fp, list(todo.values())), strict=True))
        found.update(fresh)
        with _lock:
            known = _stored(path)
            if len(known) + len(fresh) > MAX_CACHED:
                known.clear()
            known.update(fresh)
            _save(path, known)
    return [found[k] for k in keys]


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
    return _demand(fp, profile, _job_texts(session, profile, days)[0])


def _demand(fp: str, profile: Any, texts: list[str]) -> list[SkillDemand]:
    ads = _read_ads(fp, texts)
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


def _active(task: tasks.Task | None) -> bool:
    return task is not None and task.status in ("queued", "running")


def _failed_recently(task: tasks.Task | None) -> bool:
    if task is None or task.status != "error":
        return False
    updated = task.updated_at if task.updated_at.tzinfo else task.updated_at.replace(tzinfo=UTC)
    return datetime.now(UTC) - updated < RETRY_AFTER


def _prepare(payload: dict[str, Any]) -> None:
    """Per `skills_in` e `skill_demand`: una preparazione alla volta, non subito dopo un fallimento."""
    last = _last_task()
    if not _active(last) and not _failed_recently(last):
        tasks.submit(KIND, payload)


def demand_view(session: Session, profile: Any) -> SkillDemandView:
    """Per la pagina: lo stato detto all'utente, senza scrivere nulla né farlo aspettare su letture lunghe."""
    current = esco.skills_fingerprint()
    if not current:
        return SkillDemandView(status="no_esco", message=NO_ESCO)
    if not _has_labels(current):
        return SkillDemandView(status="no_esco", message=BAD_ESCO)
    if not model.available():
        return SkillDemandView(status="no_model", message=NO_MODEL)
    texts, all_ads = _job_texts(session, profile, DAYS)
    if not texts:
        return SkillDemandView(status="ok", message=NO_ADS)
    fp = _ready()
    if fp is None or len({_digest(t) for t in texts} - _stored(_ads_file(fp)).keys()) > MAX_INLINE:
        last = _last_task()
        if _failed_recently(last):
            return SkillDemandView(status="error", message=FAILED)
        return SkillDemandView(status="preparing" if _active(last) else "todo", message=PREPARING)
    items = _demand(fp, profile, texts)
    return SkillDemandView(status="ok", message="" if items else NONE_FOUND, items=items, all_ads=all_ads)


def prepare(session: Session, profile: Any) -> SkillDemandView:
    """Avvia la preparazione se serve; «Riprova» passa anche l'attesa dopo un fallimento."""
    view = demand_view(session, profile)
    if view.status not in ("todo", "error"):
        return view
    tasks.submit(KIND, {"profile_id": str(profile.id), "days": DAYS})
    return SkillDemandView(status="preparing", message=PREPARING)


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
                _read_ads(fp, _job_texts(session, profile, int(payload.get("days") or DAYS))[0])
    return {"labels": labels}


model.on_release.append(clear_cache)
task_labels.LABELS[KIND] = "Preparazione delle competenze richieste"
tasks.register(KIND, run_prepare, lane="background")
