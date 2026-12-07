"""Dati ESCO scaricati dall'app (tappa T3b, spec funzioni utili §2.2 e §2.3): il primo scaricamento parte solo al
clic, in background, con l'avanzamento e la ripresa da dove si era fermato; poi un controllo leggero ogni 90 giorni
(due richieste) e un nuovo scaricamento solo se l'API è cambiata (l'API non dice date di modifica né versioni).

Le pagine lette restano in `data/esco/.scaricamento/` finché i tre CSV non sono pronti e verificati (le voci contate
= quelle che l'API dichiara): solo allora sostituiscono quelli di prima, che tornano al loro posto se una
sostituzione fallisce. Un solo scaricamento alla volta. Dati pubblici, uguali per tutti: nessun dato dell'utente
esce e nulla si cancella con il profilo."""

import contextlib
import csv
import hashlib
import json
import math
import shutil
import threading
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import httpx
from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.core import task_labels, tasks
from searchjob.jobs import esco, esco_fetch
from searchjob.jobs.esco_fetch import EscoDownloadError

KIND = "esco.scarica"
KINDS = ("occupation", "skill")
STAGING = ".scaricamento"
STATE = "scaricamento.json"  # in `data/esco/`: quando si è scaricato e l'impronta dell'API
OCCUPATIONS, SKILLS = "occupations_it.csv", "skills_it.csv"
CHECK_EVERY = timedelta(days=90)
RETRY_CHECK = timedelta(days=1)  # un controllo non riuscito non si ripete a ogni minuto
REPLACE_TRIES = 10  # su Windows un file aperto da un lettore non si sostituisce: si riprova per qualche secondo

MISSING = "Dati ESCO non ancora scaricati."
CHANGED = ("I dati ESCO sono cambiati mentre li scaricavo: riprova e ricomincio da capo. "
           "I dati di prima restano.")
SWAP_FAILED = "Non sono riuscito a sostituire i file ESCO: restano quelli di prima. Riprova."

_start_lock = threading.Lock()  # due clic insieme: un solo task in coda
_run_lock = threading.Lock()  # un solo scaricamento alla volta in questo processo


class EscoStatus(BaseModel):
    state: Literal["missing", "downloading", "ready", "error"]
    progress: int = 0  # percentuale, solo mentre scarica
    message: str = ""
    updating: bool = False  # c'è un controllo o un aggiornamento in corso, i dati di prima restano in uso


def _dir() -> Path:
    return esco.ESCO_DIR  # letto a ogni chiamata: i test lo cambiano


def installed() -> bool:
    return (_dir() / OCCUPATIONS).exists() and (_dir() / SKILLS).exists()


def _last_task() -> tasks.Task | None:
    with Session(tasks._engine()) as s:
        return s.exec(select(tasks.Task).where(tasks.Task.kind == KIND)
                      .order_by(col(tasks.Task.created_at).desc())).first()


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def status() -> EscoStatus:
    last = _last_task()
    busy = last is not None and last.status in ("queued", "running")
    if installed():
        return EscoStatus(state="ready", updating=busy)
    if busy and last is not None:
        return EscoStatus(state="downloading", progress=last.progress,
                          message=f"Dati ESCO in scaricamento ({last.progress}%).")
    if last is not None and last.status == "error":
        return EscoStatus(state="error", message=last.error or esco_fetch.BUSY)
    return EscoStatus(state="missing", message=MISSING)


def _submit(payload: dict[str, Any]) -> None:
    with _start_lock:
        last = _last_task()
        if last is None or last.status not in ("queued", "running"):
            tasks.submit(KIND, payload)


def start() -> EscoStatus:
    """Clic su «Scarica» o «Riprova»: mette in coda lo scaricamento se non ce n'è già uno."""
    if not installed():
        _submit({})
    return status()


def poll_esco_update() -> None:
    """Ogni 90 giorni, solo dopo un primo scaricamento fatto dall'app: due richieste per sapere se l'API è cambiata."""
    state = _read_json(_dir() / STATE)
    if not state or not installed():
        return
    now = datetime.now(UTC)
    try:
        checked = _aware(datetime.fromisoformat(str(state.get("checked_at"))))
    except ValueError:
        checked = datetime.min.replace(tzinfo=UTC)
    if now - checked < CHECK_EVERY:
        return
    last = _last_task()
    if last is not None and now - _aware(last.updated_at) < RETRY_CHECK:
        return
    _submit({"check": True})


def run(payload: dict[str, Any]) -> dict[str, Any]:
    """Task «esco.scarica»: controllo leggero (`check`) o scaricamento completo con ripresa."""
    if not _run_lock.acquire(blocking=False):
        raise EscoDownloadError("Lo scaricamento dei dati ESCO è già in corso.")
    try:
        with esco_fetch.client() as http:
            if payload.get("check"):
                state = _read_json(_dir() / STATE) or {}
                if installed() and _remote_fingerprint(http) == state.get("fingerprint"):
                    _write_json(_dir() / STATE, {**state, "checked_at": datetime.now(UTC).isoformat()})
                    return {"changed": False}
            return _download(http)
    finally:
        _run_lock.release()


def _fingerprint(firsts: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(firsts, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def _remote_fingerprint(http: httpx.Client) -> str:
    firsts: dict[str, Any] = {}
    for kind in KINDS:
        data = esco_fetch.get_page(http, kind, 0, full=False)
        firsts[kind] = [data["total"], esco_fetch.first_labels(data)]
        esco_fetch._sleep(esco_fetch.PAUSE)
    return _fingerprint(firsts)


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)  # mai un file a metà
    finally:
        tmp.unlink(missing_ok=True)


def _parse(kind: str, data: dict[str, Any]) -> list[dict[str, Any]]:
    return esco_fetch.occupations(data) if kind == "occupation" else esco_fetch.skills(data)


def _page_file(staging: Path, kind: str, page: int) -> Path:
    return staging / f"{kind}-{page:04d}.json"


def _download(http: httpx.Client) -> dict[str, Any]:
    staging = _dir() / STAGING
    staging.mkdir(parents=True, exist_ok=True)
    tasks.report(1, "Leggo quante voci ha ESCO")
    totals: dict[str, int] = {}
    firsts: dict[str, Any] = {}
    first_pages: dict[str, list[dict[str, Any]]] = {}
    for kind in KINDS:  # la prima pagina si rilegge sempre: dice se i conti sono cambiati dall'ultima volta
        data = esco_fetch.get_page(http, kind, 0)
        totals[kind], firsts[kind] = data["total"], [data["total"], esco_fetch.first_labels(data)]
        first_pages[kind] = _parse(kind, data)
        esco_fetch._sleep(esco_fetch.PAUSE)
    meta = _read_json(staging / "meta.json")
    if not isinstance(meta, dict) or meta.get("firsts") != firsts:  # API cambiata: le pagine vecchie non valgono
        _clear(staging)
        staging.mkdir(parents=True, exist_ok=True)
        _write_json(staging / "meta.json", {"firsts": firsts})
    for kind in KINDS:
        _write_json(_page_file(staging, kind, 0), first_pages[kind])
    pages = {kind: max(1, math.ceil(totals[kind] / esco_fetch.PAGE)) for kind in KINDS}
    todo = [(kind, page) for kind in KINDS for page in range(pages[kind])]
    for done, (kind, page) in enumerate(todo, start=1):
        target = _page_file(staging, kind, page)
        if not isinstance(_read_json(target), list):  # già scaricata in un giro precedente: si salta
            _write_json(target, _parse(kind, esco_fetch.get_page(http, kind, page)))
            esco_fetch._sleep(esco_fetch.PAUSE)
        name = "mestieri" if kind == "occupation" else "competenze"
        tasks.report(2 + int(93 * done / len(todo)),
                     f"Scarico i dati ESCO: {name}, pagina {page + 1} di {pages[kind]}")
    tasks.report(96, "Controllo e salvo i dati ESCO")
    counts = _build_and_swap(staging, pages, totals)
    _write_json(_dir() / STATE, {"fingerprint": _fingerprint(firsts), "totals": totals,
                                 "downloaded_at": datetime.now(UTC).isoformat(),
                                 "checked_at": datetime.now(UTC).isoformat()})
    _clear(staging)
    return counts


def _collect(staging: Path, kind: str, pages: int) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for page in range(pages):
        for item in _read_json(_page_file(staging, kind, page)) or []:
            out.setdefault(item["uri"], item)
    return out


def _build_and_swap(staging: Path, pages: dict[str, int], totals: dict[str, int]) -> dict[str, int]:
    occupations = _collect(staging, "occupation", pages["occupation"])
    skills = _collect(staging, "skill", pages["skill"])
    if len(occupations) != totals["occupation"] or len(skills) != totals["skill"] or not occupations or not skills:
        _clear(staging)  # le pagine si sono spostate durante lo scaricamento: si ricomincia
        raise EscoDownloadError(CHANGED)
    files = {OCCUPATIONS: _occupation_rows(occupations), SKILLS: _skill_rows(skills),
             esco.RELATIONS: _relation_rows(occupations, skills)}
    if len(files[esco.RELATIONS]) <= 1:
        _clear(staging)
        raise EscoDownloadError(CHANGED)
    built = {name: _write_csv(staging / f"{name}.nuovo", rows) for name, rows in files.items()}
    _swap(built)
    esco.load_index.cache_clear()
    esco.load_relations.cache_clear()
    return {"occupations": len(occupations), "skills": len(skills), "relations": len(files[esco.RELATIONS]) - 1}


def _occupation_rows(items: dict[str, dict[str, Any]]) -> list[list[str]]:
    rows = [["conceptType", "conceptUri", "iscoGroup", "preferredLabel", "altLabels", "status", "code"]]
    rows += [["Occupation", o["uri"], o["isco"], o["label"], "\n".join(o["alt"]), o["status"], o["code"]]
             for o in items.values()]
    return rows


def _skill_rows(items: dict[str, dict[str, Any]]) -> list[list[str]]:
    rows = [["conceptType", "conceptUri", "skillType", "reuseLevel", "preferredLabel", "altLabels", "status"]]
    rows += [["KnowledgeSkillCompetence", s["uri"], s["type"], s["reuse"], s["label"], "\n".join(s["alt"]),
              s["status"]] for s in items.values()]
    return rows


def _relation_rows(occupations: dict[str, dict[str, Any]], skills: dict[str, dict[str, Any]]) -> list[list[str]]:
    rows = [["occupationUri", "occupationLabel", "relationType", "skillType", "skillUri", "skillLabel"]]
    for occ in occupations.values():
        for kind in ("essential", "optional"):
            for uri in dict.fromkeys(occ[kind]):
                skill = skills.get(uri) or {}
                rows.append([occ["uri"], occ["label"], kind, skill.get("type", ""), uri, skill.get("label", "")])
    return rows


def _write_csv(path: Path, rows: list[list[str]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(rows)
    with path.open(encoding="utf-8", newline="") as f:  # verifica: si rilegge tutto, righe comprese
        if sum(1 for _ in csv.reader(f)) != len(rows):
            raise EscoDownloadError(SWAP_FAILED)
    return path


def _replace(source: Path, target: Path) -> None:
    for attempt in range(REPLACE_TRIES):
        try:
            source.replace(target)
            return
        except PermissionError:  # Windows: un lettore ha il file aperto
            if attempt == REPLACE_TRIES - 1:
                raise
            time.sleep(0.2)


def _swap(built: dict[str, Path]) -> None:
    """Tutto o niente: i file di prima vanno da parte e tornano al loro posto se una sostituzione fallisce."""
    folder = _dir()
    saved: dict[Path, Path] = {}
    placed: list[Path] = []
    try:
        for name, new in built.items():
            target = folder / name
            if target.exists():
                backup = folder / f".{name}.prima"
                _replace(target, backup)
                saved[target] = backup
            _replace(new, target)
            placed.append(target)
    except OSError as exc:
        for target in placed:
            if target not in saved:
                target.unlink(missing_ok=True)
        for target, backup in saved.items():
            with contextlib.suppress(OSError):
                _replace(backup, target)
        raise EscoDownloadError(SWAP_FAILED) from exc
    for backup in saved.values():
        backup.unlink(missing_ok=True)


def _clear(staging: Path) -> None:
    shutil.rmtree(staging, ignore_errors=True)


task_labels.LABELS[KIND] = "Scaricamento dei dati ESCO"
tasks.register(KIND, run, lane="background")
tasks.register_periodic(poll_esco_update)
