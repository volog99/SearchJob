"""Dati ESCO scaricati dall'app (tappa T3b, spec funzioni utili §2.2 e §2.3): il primo scaricamento parte solo al
clic, nella corsia degli scaricamenti (non ferma ricerca e CV), con l'avanzamento, i minuti stimati e la ripresa.

Versione fissa: v1.2.1 (o v1.2.0) o una successiva con conti diversi (oggi v1.2.1: 3039 mestieri, 13939 competenze), salvata nello
stato. Ogni 90 giorni si prova la versione successiva (formato verificato) e solo se c'è si riscarica. Le pagine
restano in `data/esco/.scaricamento/`; alla ripresa prima e ultima pagina si riconfrontano. I tre CSV sostituiscono
quelli di prima solo se i conti tornano, tutti insieme. Dopo un errore temporaneo (rete, sito occupato) si riprende
da soli dopo 10 minuti o più. Dati pubblici, uguali per tutti: nessun dato dell'utente esce."""

import contextlib
import csv
import json
import math
import shutil
import threading
import time
import uuid
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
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
LANE = "downloads"
KINDS = ("occupation", "skill")
# da dove si parte: v1.2.1 se risponde, se no v1.2.0 (dal vivo il 07/12/2026 hanno gli stessi conti, 3039 mestieri e
# 13939 competenze: dai conti non si distinguono, quindi si parte dalla più recente nota)
BASE_VERSIONS = ("v1.2.1", "v1.2.0")
MAX_PROBES = 10  # richieste per cercare la versione più recente: oltre, qualcosa non va
STAGING = ".scaricamento"
STATE = "scaricamento.json"  # in `data/esco/`: versione e date
ERROR = "errore.json"  # in `.scaricamento/`: l'ultimo errore temporaneo, per la ripresa automatica
OCCUPATIONS, SKILLS = "occupations_it.csv", "skills_it.csv"
PARALLEL = 3  # pagine dei mestieri chieste insieme (le più lente); un 429 riporta a una alla volta
SECONDS = {"occupation": 10.0, "skill": 3.6}  # stima per pagina, con il parallelo e la pausa (misure del 07/12/2026)
CHECK_EVERY = timedelta(days=90)
RETRY_CHECK = timedelta(days=1)  # un controllo non riuscito non si ripete a ogni minuto
RESUME_AFTER = timedelta(minutes=10)  # ripresa automatica dopo un errore temporaneo, raddoppia fino a 6 ore
RESUME_MAX = timedelta(hours=6)
REPLACE_TRIES = 10  # su Windows un file aperto da un lettore non si sostituisce: si riprova per qualche secondo
NAMES = {"occupation": "mestieri", "skill": "competenze"}

MISSING = "Dati ESCO non ancora scaricati."
UNREADABLE = "I file ESCO sul PC non si leggono: scaricali di nuovo."
CHANGED = ("I dati ESCO sono cambiati mentre li scaricavo: riprova e ricomincio da capo. "
           "I dati di prima restano.")
TOO_MANY_VERSIONS = ("Il sito ESCO dichiara troppe versioni nuove una dopo l'altra: non scarico nulla e i dati di "
                     "prima restano. Riprova più tardi.")
SWAP_FAILED ="Non sono riuscito a sostituire i file ESCO: restano quelli di prima. Riprova."
AUTO_RESUME = "Riprovo da solo più tardi, oppure premi «Riprova»."

_start_lock = threading.Lock()  # due clic insieme: un solo task in coda
_run_lock = threading.Lock()  # un solo scaricamento alla volta in questo processo


class EscoStatus(BaseModel):
    state: Literal["missing", "downloading", "ready", "error"]
    progress: int = 0  # percentuale pesata sul tempo, solo mentre scarica
    message: str = ""
    detail: str = ""  # «mestieri, pagina 7 di 31 · circa 12 minuti»
    updating: bool = False  # controllo o aggiornamento in corso, i dati di prima restano in uso


def _dir() -> Path:
    return esco.ESCO_DIR  # letto a ogni chiamata: i test lo cambiano


def _readable(path: Path) -> bool:
    try:
        with path.open(encoding="utf-8", newline="") as f:
            header = next(csv.reader(f), [])
    except (OSError, UnicodeDecodeError, csv.Error):
        return False
    return {"conceptUri", "preferredLabel"} <= set(header)


def installed() -> bool:
    """I due file che servono ci sono e si leggono (con file rovinati si può riscaricare dall'app)."""
    return _readable(_dir() / OCCUPATIONS) and _readable(_dir() / SKILLS)


def _last_task() -> tasks.Task | None:
    with Session(tasks._engine()) as s:
        return s.exec(select(tasks.Task).where(tasks.Task.kind == KIND)
                      .order_by(col(tasks.Task.created_at).desc())).first()


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def status() -> EscoStatus:
    """Sola lettura: nessun file cambia."""
    last = _last_task()
    busy = last is not None and last.status in ("queued", "running")
    if installed():
        return EscoStatus(state="ready", updating=busy)
    if busy and last is not None:
        return EscoStatus(state="downloading", progress=last.progress, detail=last.detail or "",
                          message=f"Dati ESCO in scaricamento ({last.progress}%).")
    if last is not None and last.status == "error":
        message = last.error or esco_fetch.BUSY
        if _read_json(_dir() / STAGING / ERROR):
            message = f"{message} {AUTO_RESUME}"
        return EscoStatus(state="error", message=message)
    exists = (_dir() / OCCUPATIONS).exists() or (_dir() / SKILLS).exists()
    return EscoStatus(state="missing", message=UNREADABLE if exists else MISSING)


def _submit(payload: dict[str, Any]) -> None:
    with _start_lock:
        last = _last_task()
        if last is None or last.status not in ("queued", "running"):
            tasks.submit(KIND, payload)


def start() -> EscoStatus:
    """Clic su «Scarica» o «Riprova»: mette in coda lo scaricamento se non ce n'è già uno."""
    _restore_if_idle()
    if not installed():
        _submit({})
    return status()


def _resume_delay(error: dict[str, Any]) -> timedelta:
    failures = min(10, max(1, int(error.get("failures") or 1)))  # oltre 6 ore non cresce
    delay: timedelta = min(RESUME_MAX, RESUME_AFTER * (2 ** (failures - 1)))
    return max(delay, timedelta(seconds=float(error.get("retry_in") or 0)))


def poll_esco_update() -> None:
    """Ogni minuto, senza rete: ripresa automatica dopo un errore temporaneo; ogni 90 giorni, solo dopo un primo
    scaricamento dall'app, il controllo della versione successiva."""
    _restore_if_idle()
    now, last = datetime.now(UTC), _last_task()
    error = _read_json(_dir() / STAGING / ERROR)
    if isinstance(error, dict) and last is not None and last.status == "error":
        if now - _aware(last.updated_at) >= _resume_delay(error):
            _submit({"check": True} if error.get("check") else {})
        return
    state = _read_json(_dir() / STATE)
    if not isinstance(state, dict) or not installed():
        return
    try:
        checked = _aware(datetime.fromisoformat(str(state.get("checked_at"))))
    except ValueError:
        checked = datetime.min.replace(tzinfo=UTC)
    if now - checked < CHECK_EVERY:
        return
    if last is not None and now - _aware(last.updated_at) < RETRY_CHECK:
        return
    _submit({"check": True})


def run(payload: dict[str, Any]) -> dict[str, Any]:
    """Task «esco.scarica»: controllo della versione successiva (`check`) o scaricamento con ripresa."""
    if not _run_lock.acquire(blocking=False):
        raise EscoDownloadError("Lo scaricamento dei dati ESCO è già in corso.")
    try:
        _restore_backups()
        with esco_fetch.client() as http:
            return _run(http, bool(payload.get("check")))
    except EscoDownloadError as exc:
        _note_error(exc, bool(payload.get("check")))
        raise
    except Exception:  # un errore imprevisto non è temporaneo: niente ripresa automatica, serve «Riprova»
        with contextlib.suppress(OSError):
            (_dir() / STAGING / ERROR).unlink(missing_ok=True)
        raise
    finally:
        _run_lock.release()


def _restore_if_idle() -> None:
    """Le copie `.prima` si toccano solo se nessuno scaricamento sta sostituendo i file in questo momento."""
    if _run_lock.acquire(blocking=False):
        try:
            _restore_backups()
        finally:
            _run_lock.release()


def _run(http: httpx.Client, check: bool) -> dict[str, Any]:
    state = _read_json(_dir() / STATE)
    state = state if isinstance(state, dict) else {}
    meta = _read_json(_dir() / STAGING / "meta.json")
    if check and installed():
        current = str(state.get("version") or BASE_VERSIONS[0])
        saved = state.get("totals") or {}
        occ, skl = saved.get("occupation"), saved.get("skill")
        newer = _newest(http, current, (occ, skl) if isinstance(occ, int) and isinstance(skl, int) else None)
        if newer == current:
            _write_json(_dir() / STATE, {**state, "checked_at": datetime.now(UTC).isoformat()})
            _clear(_dir() / STAGING)
            return {"changed": False, "version": current}
        return _download(http, newer)
    if isinstance(meta, dict) and meta.get("version"):  # ripresa: stessa versione di prima
        return _download(http, str(meta["version"]))
    tasks.report(1, "Cerco la versione più recente dei dati ESCO")
    return _download(http, _newest(http, None))


def _probe(http: httpx.Client, version: str) -> tuple[int, int] | None:
    totals = esco_fetch.version_totals(http, version)
    esco_fetch._sleep(esco_fetch.PAUSE)
    return totals


def _newest(http: httpx.Client, start: str | None, totals: tuple[int, int] | None = None) -> str:
    """Da `start` (senza: la prima di `BASE_VERSIONS` che risponde), la versione successiva che risponde con il
    formato atteso e un numero diverso di mestieri o di competenze (una versione che ripete gli stessi conti non è
    più recente), finché ce n'è una; al massimo `MAX_PROBES` prove."""
    probes, current = 0, start
    if current is None:
        for base in BASE_VERSIONS:
            probes += 1
            totals = _probe(http, base)
            if totals is not None:
                current = base
                break
    elif totals is None:
        probes, totals = 1, _probe(http, current)
    if current is None or totals is None:
        raise EscoDownloadError(esco_fetch.BAD_FORMAT)
    while True:
        for candidate in esco_fetch.next_versions(current):
            if probes >= MAX_PROBES:
                raise EscoDownloadError(TOO_MANY_VERSIONS)
            probes += 1
            found = _probe(http, candidate)
            if found is not None and found != totals:  # mestieri o competenze in numero diverso
                current, totals = candidate, found
                break
        else:
            return current


def _note_error(exc: EscoDownloadError, check: bool) -> None:
    staging = _dir() / STAGING
    if not exc.temporary:  # serve un clic su «Riprova»
        with contextlib.suppress(OSError):
            (staging / ERROR).unlink(missing_ok=True)
        return
    old = _read_json(staging / ERROR)
    failures = int(old.get("failures") or 0) + 1 if isinstance(old, dict) else 1
    with contextlib.suppress(OSError):
        _write_json(staging / ERROR, {"failures": failures, "retry_in": exc.retry_in, "check": check,
                                      "at": datetime.now(UTC).isoformat()})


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


class _Progress:
    """Percentuale pesata sul tempo (una pagina di mestieri vale circa 6 di competenze) e minuti stimati, corretti
    con il tempo vero delle pagine scaricate in questo giro."""

    def __init__(self, pages: dict[str, int], done: dict[str, set[int]]) -> None:
        self.pages, self.done = pages, done
        self.total = sum(SECONDS[k] * pages[k] for k in KINDS)
        self.started, self.expected = time.monotonic(), 0.0

    def left(self) -> float:
        return sum(SECONDS[k] * (self.pages[k] - len(self.done[k])) for k in KINDS)

    def add(self, kind: str, page: int, *, fetched: bool) -> None:
        self.done[kind].add(page)
        self.expected += SECONDS[kind] if fetched else 0.0
        factor = (time.monotonic() - self.started) / self.expected if self.expected >= 30 else 1.0
        minutes = self.left() * factor / 60
        when = "meno di un minuto" if minutes < 1 else f"circa {math.ceil(minutes)} minuti"
        percent = 2 + int(93 * (self.total - self.left()) / max(self.total, 1))
        tasks.report(percent, f"{NAMES[kind].capitalize()}, pagina {len(self.done[kind])} di {self.pages[kind]}"
                              f" · {when}")


def _download(http: httpx.Client, version: str) -> dict[str, Any]:
    staging = _dir() / STAGING
    meta = _read_json(staging / "meta.json")
    if not isinstance(meta, dict) or meta.get("version") != version:
        _clear(staging)
        meta = {"version": version, "totals": {}}
    staging.mkdir(parents=True, exist_ok=True)
    _write_json(staging / "meta.json", meta)
    totals: dict[str, int] = {}
    for kind in KINDS:  # prima pagina: quante voci; alla ripresa deve coincidere con quella salvata
        data = esco_fetch.get_page(http, kind, 0, version=version)
        esco_fetch._sleep(esco_fetch.PAUSE)
        totals[kind], first = data["total"], _parse(kind, data)
        saved = _read_json(_page_file(staging, kind, 0))
        if meta["totals"].get(kind) not in (None, totals[kind]) or (saved is not None and saved != first):
            _clear(staging)
            raise EscoDownloadError(CHANGED)
        _write_json(_page_file(staging, kind, 0), first)
    meta["totals"] = totals
    _write_json(staging / "meta.json", meta)
    pages = {kind: max(1, math.ceil(totals[kind] / esco_fetch.PAGE)) for kind in KINDS}
    for kind in KINDS:  # ultima pagina già scaricata in un giro precedente: si riconfronta
        last = pages[kind] - 1
        saved = _read_json(_page_file(staging, kind, last)) if last else None
        if isinstance(saved, list):
            fresh = _parse(kind, esco_fetch.get_page(http, kind, last, version=version))
            esco_fetch._sleep(esco_fetch.PAUSE)
            if fresh != saved:
                _clear(staging)
                raise EscoDownloadError(CHANGED)
    done = {k: {p for p in range(pages[k]) if isinstance(_read_json(_page_file(staging, k, p)), list)}
            for k in KINDS}
    progress = _Progress(pages, {k: set() for k in KINDS})
    for kind in KINDS:
        for page in sorted(done[kind]):
            progress.add(kind, page, fetched=False)
    tasks.report(2, "Scarico i dati ESCO")
    _fetch_pages(http, version, "occupation", sorted(set(range(pages["occupation"])) - done["occupation"]),
                 progress, PARALLEL)
    _fetch_pages(http, version, "skill", sorted(set(range(pages["skill"])) - done["skill"]), progress, 1)
    tasks.report(96, "Controllo e salvo i dati ESCO")
    counts = _build_and_swap(staging, pages, totals)
    now = datetime.now(UTC).isoformat()
    _write_json(_dir() / STATE, {"version": version, "totals": totals, "downloaded_at": now, "checked_at": now})
    _clear(staging)
    return {**counts, "version": version}


def _fetch_pages(http: httpx.Client, version: str, kind: str, todo: list[int], progress: _Progress,
                 parallel: int) -> None:
    """Pagine mancanti, `parallel` alla volta con un freno comune (429, `Retry-After`). L'avanzamento si scrive
    dal thread del task: i thread di lavoro non conoscono il task corrente."""
    staging = _dir() / STAGING
    pace = esco_fetch.Pace(parallel)

    def one(page: int) -> int:
        data = esco_fetch.get_page(http, kind, page, version=version, pace=pace)
        _write_json(_page_file(staging, kind, page), _parse(kind, data))
        esco_fetch._sleep(esco_fetch.PAUSE)
        return page

    pool = ThreadPoolExecutor(max_workers=max(1, parallel), thread_name_prefix="esco")
    try:
        futures: list[Future[int]] = [pool.submit(one, page) for page in todo]
        for future in as_completed(futures):
            progress.add(kind, future.result(), fetched=True)
    finally:
        pool.shutdown(wait=True, cancel_futures=True)  # al primo errore le pagine non partite si annullano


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


def _backup(name: str) -> Path:
    return _dir() / f".{name}.prima"


def _restore_backups() -> None:
    """Dopo un arresto a metà sostituzione: un file che manca torna dalla copia di prima; le copie inutili vanno via."""
    for name in (OCCUPATIONS, SKILLS, esco.RELATIONS):
        backup, target = _backup(name), _dir() / name
        if not backup.exists():
            continue
        with contextlib.suppress(OSError):
            if target.exists():
                backup.unlink()
            else:
                _replace(backup, target)


def _swap(built: dict[str, Path]) -> None:
    """Tutto o niente: i file di prima vanno da parte e tornano al loro posto se una sostituzione fallisce."""
    saved: dict[Path, Path] = {}
    placed: list[Path] = []
    try:
        for name, new in built.items():
            target = _dir() / name
            if target.exists():
                _replace(target, _backup(name))
                saved[target] = _backup(name)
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
tasks.register(KIND, run, lane=LANE)
tasks.register_periodic(poll_esco_update)
