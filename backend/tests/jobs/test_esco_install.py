"""Dati ESCO scaricati dall'app (T3b): solo server finto (httpx.MockTransport), mai la rete vera né `data/` vero."""

import contextlib
import json
import threading
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, col, delete, select, update

from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.jobs import esco, esco_fetch, esco_install
from searchjob.jobs.esco_fetch import EscoDownloadError

S = "http://data.europa.eu/esco/skill/"
OCC = "http://data.europa.eu/esco/occupation/"


def _occ(n: int, label: str, alts: list[str], essential: list[str], optional: list[str] | None = None,
         isco: str | None = "4321", code: str = "4321.1") -> dict[str, Any]:
    links: dict[str, Any] = {"hasEssentialSkill": [{"uri": S + s, "title": s} for s in essential],
                             "hasOptionalSkill": [{"uri": S + s} for s in optional or []]}
    if isco:
        links["broaderIscoGroup"] = [{"uri": f"http://data.europa.eu/esco/isco/C{isco}", "code": isco}]
    return {"uri": f"{OCC}finto-{n}", "title": label, "preferredLabel": {"it": label, "en": "fake"},
            "alternativeLabel": {"it": alts, "en": ["fake"]}, "status": "released", "code": code, "_links": links}


def _skill(name: str, label: str, alts: list[str] | None = None, kind: str = "skill") -> dict[str, Any]:
    return {"uri": S + name, "title": label, "preferredLabel": {"it": label},
            "alternativeLabel": {"it": alts} if alts else {"en": ["x"]}, "status": "released",
            "_links": {"hasSkillType": [{"uri": f"http://data.europa.eu/esco/skill-type/{kind}"}],
                       "hasReuseLevel": [{"uri": "http://data.europa.eu/esco/skill-reuse-level/sector-specific"}]}}


OCCUPATIONS = [
    _occ(1, "magazziniere", ["addetto al magazzino", "magazziniera"], ["muletto"], ["excel"]),
    _occ(2, "cuoco", ["cuoca"], ["cucina"]),
    _occ(3, "capo cuoco", [], ["cucina"], isco=None, code="5120.1.2"),  # mestiere figlio: ISCO dal codice
]
SKILLS = [_skill("muletto", "utilizzare carrelli elevatori", ["guidare il muletto"]),
          _skill("excel", "Microsoft Excel", kind="knowledge"), _skill("cucina", "preparare pietanze"),
          _skill("saldare", "saldare metalli"), _skill("guidare", "guidare furgoni")]

Reply = httpx.Response | Exception | None


class FakeEsco:
    """Server ESCO finto come l'API vera (verificata il 07/12/2026): `offset` = numero di pagina, `selectedVersion`
    sconosciuta → 500 «Invalid ESCO version», con `full=false` le voci senza etichette alternative né collegamenti."""

    def __init__(self) -> None:
        self.versions: dict[str, dict[str, list[dict[str, Any]]]] = {}
        self.versions["v1.2.0"] = {"occupation": OCCUPATIONS[:2], "skill": list(SKILLS)}  # più vecchia, più corta
        self.versions["v1.2.1"] = {"occupation": list(OCCUPATIONS), "skill": list(SKILLS)}
        self.total: dict[str, int] = {}
        self.calls: list[tuple[str, int, str, str, int]] = []
        self.faults: dict[tuple[str, int], list[Reply]] = {}
        self.always: Callable[[httpx.Request], Reply] | None = None
        self.delay = 0.0  # secondi veri per richiesta, per misurare quante vanno insieme
        self.inflight, self.peaks = 0, []  # type: tuple[int, list[int]]
        self._lock = threading.Lock()

    def items(self, kind: str, version: str = "v1.2.1") -> list[dict[str, Any]]:
        return self.versions[version][kind]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        q = request.url.params
        kind, page, limit, full = q["type"], int(q["offset"]), int(q["limit"]), q["full"]
        version = q.get("selectedVersion", "")
        assert q["language"] == "it" and request.url.path == "/esco/api/search"
        with self._lock:
            self.calls.append((kind, page, full, version, limit))
            self.inflight += 1
            self.peaks.append(self.inflight)
        try:
            if self.delay:
                time.sleep(self.delay)
            return self._reply(request, kind, page, limit, full, version)
        finally:
            with self._lock:
                self.inflight -= 1

    def _reply(self, request: httpx.Request, kind: str, page: int, limit: int, full: str,
               version: str) -> httpx.Response:
        reply = self.always(request) if self.always else None
        if reply is None and limit != 1 and self.faults.get((kind, page)):  # guasti sulle pagine, non sulle prove
            reply = self.faults[(kind, page)].pop(0)
        if isinstance(reply, Exception):
            raise reply
        if reply is not None:
            return reply
        if version not in self.versions:
            return httpx.Response(500, json={"logref": "ConstraintViolationException", "status": 500,
                                             "message": "storeEscoVersion.selectedVersion: Invalid ESCO version"})
        items = self.items(kind, version)[page * limit:(page + 1) * limit]
        if full != "true":
            items = [{k: v for k, v in i.items() if k not in ("alternativeLabel", "_links")} for i in items]
        body = {"total": self.total.get(kind, len(self.items(kind, version))), "offset": page, "limit": limit,
                "_embedded": {"results": items}}
        return httpx.Response(200, json=body)

    def pages(self) -> list[tuple[str, int]]:
        """Pagine vere chieste (le prove delle versioni hanno `limit=1`)."""
        return sorted((k, p) for k, p, _f, _v, limit in self.calls if limit != 1)

    def probes(self) -> list[str]:
        """Versioni provate (una prova = mestieri, più competenze se la versione c'è)."""
        return [v for k, _p, _f, v, limit in self.calls if limit == 1 and k == "occupation"]


@pytest.fixture()
def server(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, db: Session) -> Iterator[FakeEsco]:
    fake = FakeEsco()
    monkeypatch.setattr(esco, "ESCO_DIR", tmp_path / "esco")
    monkeypatch.setattr(esco_fetch, "_transport", httpx.MockTransport(fake))
    monkeypatch.setattr(esco_fetch, "PAGE", 2)
    monkeypatch.setattr(esco_install, "PARALLEL", 1)  # ordine fisso; il parallelo ha la sua prova
    now, waits = [1000.0], []

    def sleep(seconds: float) -> None:  # orologio finto: le attese si contano e non si aspettano
        waits.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(esco_fetch, "_sleep", sleep)
    monkeypatch.setattr(esco_fetch, "_clock", lambda: now[0])
    fake.waits = waits  # type: ignore[attr-defined]

    def wipe() -> None:
        db.exec(delete(tasks.Task).where(col(tasks.Task.kind) == esco_install.KIND))  # type: ignore[call-overload]
        db.commit()

    wipe()
    esco.load_index.cache_clear()
    esco.load_relations.cache_clear()
    yield fake
    wipe()
    esco.load_index.cache_clear()
    esco.load_relations.cache_clear()


def _waits(fake: FakeEsco) -> list[float]:
    return [w for w in fake.waits if w != esco_fetch.PAUSE]  # type: ignore[attr-defined]


def _pages_only(fake: FakeEsco, reply: Callable[[], httpx.Response | Exception]) -> None:
    """Guasto sulle pagine, non sulle prove delle versioni."""
    fake.always = lambda r: reply() if r.url.params["limit"] != "1" else None


ALL_PAGES = [("occupation", 0), ("occupation", 1), ("skill", 0), ("skill", 1), ("skill", 2)]


def test_download_picks_the_newest_version_and_rebuilds_the_files(server: FakeEsco) -> None:
    counts = esco_install.run({})
    assert counts == {"occupations": 3, "skills": 5, "relations": 4, "version": "v1.2.1"}
    assert server.probes() == ["v1.2.1", "v1.2.2", "v1.3.0", "v2.0.0"]  # v1.2.1, poi le successive
    assert {v for *_x, v, limit in server.calls if limit != 1} == {"v1.2.1"}
    assert esco.synonyms("magazziniere") == ["addetto al magazzino", "magazziniera"]
    assert esco.skill_group("guidare il muletto") == "utilizzare carrelli elevatori"
    assert esco.occupation_uri("cuoca") == f"{OCC}finto-2"
    assert {o.labels[0]: o.isco for o in esco.occupations()} == {"magazziniere": "4321", "cuoco": "4321",
                                                                 "capo cuoco": "5120"}
    relations = esco.load_relations()
    assert relations is not None and relations.essential[f"{OCC}finto-1"] == {S + "muletto"}
    assert relations.optional[f"{OCC}finto-1"] == {S + "excel"}
    assert relations.by_skill[S + "cucina"] == {f"{OCC}finto-2", f"{OCC}finto-3"}
    skills = (esco.ESCO_DIR / "skills_it.csv").read_text(encoding="utf-8")
    assert "knowledge" in skills and "skill/competence" in skills
    assert server.pages() == ALL_PAGES  # ogni pagina una volta sola
    assert not (esco.ESCO_DIR / esco_install.STAGING).exists()
    state = json.loads((esco.ESCO_DIR / esco_install.STATE).read_text(encoding="utf-8"))
    assert state["version"] == "v1.2.1" and state["totals"] == {"occupation": 3, "skill": 5}


def test_without_network_a_clear_error_and_then_it_resumes(server: FakeEsco) -> None:
    server.faults[("skill", 2)] = [httpx.ConnectError("giù")] * 3
    with pytest.raises(EscoDownloadError) as err:
        esco_install.run({})
    assert str(err.value) == esco_fetch.NO_NETWORK and err.value.temporary
    assert _waits(server) == [2.0, 4.0]  # senza rete si avvisa dopo tre tentativi
    assert not esco_install.installed()
    server.calls.clear()
    esco_install.run({})
    # stessa versione, nessuna prova; riletta la prima pagina di ogni tipo, riconfrontata l'ultima già scaricata
    # (mestieri, pagina 1), poi solo la pagina mancante: la pagina 1 delle competenze non si richiede
    assert server.probes() == []
    assert server.pages() == [("occupation", 0), ("occupation", 1), ("skill", 0), ("skill", 2)]
    assert esco_install.installed()


@pytest.mark.parametrize("where", ["first", "last"])
def test_pages_changed_before_a_resume_start_over(server: FakeEsco, where: str) -> None:
    server.faults[("skill", 2)] = [httpx.ConnectError("giù")] * 3
    with pytest.raises(EscoDownloadError):
        esco_install.run({})
    index = 0 if where == "first" else 2  # pagina 0 o ultima pagina (1) dei mestieri
    server.items("occupation")[index] = _occ(9, "carrellista", [], ["muletto"])
    with pytest.raises(EscoDownloadError) as err:
        esco_install.run({})
    assert str(err.value) == esco_install.CHANGED
    assert not (esco.ESCO_DIR / esco_install.STAGING).exists()
    server.calls.clear()
    esco_install.run({})  # da capo, con le pagine nuove
    assert server.pages() == ALL_PAGES
    assert esco.occupation_uri("carrellista") == f"{OCC}finto-9"


def test_retry_after_is_respected_and_temporary_errors_wait_longer(server: FakeEsco) -> None:
    server.faults[("skill", 1)] = [httpx.Response(429, headers={"Retry-After": "7"}),
                                   httpx.Response(503), httpx.ReadTimeout("lento")]
    esco_install.run({})
    assert _waits(server) == [7.0, 4.0, 8.0]
    assert esco_install.installed()


def test_a_long_retry_after_is_not_waited_for_and_resumes_by_itself_later(server: FakeEsco) -> None:
    server.faults[("occupation", 1)] = [httpx.Response(429, headers={"Retry-After": "3600"})]
    esco_install.start()
    tasks.run_pending(ignore_schedule=True, lane=esco_install.LANE)
    failed = esco_install.status()
    assert failed.state == "error" and "aspettare 60 minuti" in failed.message
    assert esco_install.AUTO_RESUME in failed.message and 3600.0 not in _waits(server)
    _age_last_task(minutes=11)
    esco_install.poll_esco_update()
    assert len(_tasks()) == 1  # il sito ha chiesto un'ora: dopo 11 minuti non si riparte
    _age_last_task(minutes=61)
    esco_install.poll_esco_update()
    assert len(_tasks()) == 2
    tasks.run_pending(ignore_schedule=True, lane=esco_install.LANE)
    assert esco_install.status().state == "ready"


def test_temporary_errors_resume_by_themselves_after_ten_minutes(server: FakeEsco) -> None:
    _pages_only(server, lambda: httpx.ConnectError("giù"))
    esco_install.start()
    tasks.run_pending(ignore_schedule=True, lane=esco_install.LANE)
    esco_install.poll_esco_update()
    assert len(_tasks()) == 1  # appena fallito: si aspetta
    _age_last_task(minutes=11)
    esco_install.poll_esco_update()
    assert len(_tasks()) == 2
    tasks.run_pending(ignore_schedule=True, lane=esco_install.LANE)  # di nuovo senza rete: ora 20 minuti
    _age_last_task(minutes=11)
    esco_install.poll_esco_update()
    assert len(_tasks()) == 2
    server.always = None
    _age_last_task(minutes=21)
    esco_install.poll_esco_update()
    tasks.run_pending(ignore_schedule=True, lane=esco_install.LANE)
    assert esco_install.status().state == "ready"


def test_permanent_errors_and_bad_format_are_not_retried_nor_resumed(server: FakeEsco) -> None:
    server.faults[("occupation", 0)] = [httpx.Response(404)]
    with pytest.raises(EscoDownloadError, match="codice 404") as err:
        esco_install.run({})
    assert not err.value.temporary
    assert not (esco.ESCO_DIR / esco_install.STAGING / esco_install.ERROR).exists()
    server.faults[("occupation", 0)] = [httpx.Response(200, json={"results": []})]
    with pytest.raises(EscoDownloadError) as err:
        esco_install.run({})
    assert str(err.value) == esco_fetch.BAD_FORMAT
    assert server.pages() == [("occupation", 0), ("occupation", 0)] and _waits(server) == []


def test_busy_server_gives_up_after_the_last_try(server: FakeEsco) -> None:
    _pages_only(server, lambda: httpx.Response(502))
    with pytest.raises(EscoDownloadError) as err:
        esco_install.run({})
    assert str(err.value) == esco_fetch.BUSY
    assert _waits(server) == [2.0, 4.0, 8.0, 16.0, 32.0] and len(server.pages()) == esco_fetch.MAX_TRIES


def test_occupation_pages_go_in_parallel_and_a_429_brakes_them(server: FakeEsco,
                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(esco_install, "PARALLEL", 3)
    for n in range(4, 12):
        server.items("occupation").append(_occ(n, f"mestiere {n}", [], ["cucina"]))
    server.delay = 0.05
    esco_install.run({})
    peaks = [p for p, (k, _p, _f, _v, limit) in zip(server.peaks, server.calls, strict=True) if limit != 1]
    assert 2 <= max(peaks) <= 3  # mai più di 3 insieme
    server.calls.clear()
    server.peaks.clear()
    (esco.ESCO_DIR / esco_install.STATE).unlink()
    brake_at: list[int] = []  # richieste partite fin qui, quando arriva il 429
    alone_from: list[int] = []  # richieste partite fin qui, quando entra il primo posto preso a freno già scattato

    class Watched(esco_fetch.Pace):
        def __init__(self, parallel: int = 1) -> None:
            super().__init__(parallel)
            self.shared = parallel > 1  # le prove delle versioni hanno un freno loro, già a limite 1

        @contextlib.contextmanager
        def slot(self) -> Iterator[None]:
            with super().slot():
                with server._lock:
                    if self.shared and self.limit == 1 and not alone_from:  # a limite 1 il posto è preso solo da chi è solo
                        alone_from.append(len(server.calls))
                yield

    monkeypatch.setattr(esco_fetch, "Pace", Watched)

    def brake() -> httpx.Response:
        brake_at.append(len(server.calls))
        return httpx.Response(429, headers={"Retry-After": "5"})

    server.always = lambda r: brake() if r.url.params["offset"] == "2" and not brake_at else None
    assert esco_install.run({})["occupations"] == 11
    # Le richieste già ammesse prima del freno finiscono insieme alle altre: si conta da quando il freno comanda.
    assert brake_at and alone_from and len(server.calls) > alone_from[0]
    assert max(server.peaks[alone_from[0]:]) == 1  # dopo il 429 una richiesta alla volta


def test_pace_holds_every_request_and_drops_to_one(monkeypatch: pytest.MonkeyPatch) -> None:
    now, waits = [0.0], []
    monkeypatch.setattr(esco_fetch, "_clock", lambda: now[0])
    monkeypatch.setattr(esco_fetch, "_sleep", waits.append)
    pace = esco_fetch.Pace(3)
    pace.hold(5)
    with pace.slot():
        pass
    assert waits == [5] and pace.limit == 1


def test_a_429_brakes_before_the_slot_is_free(monkeypatch: pytest.MonkeyPatch) -> None:
    """Il freno scatta con il posto ancora occupato: liberato prima, una richiesta in attesa partiva lo stesso."""
    monkeypatch.setattr(esco_fetch, "_sleep", lambda s: None)
    replies = [httpx.Response(429), httpx.Response(200, json={"total": 1})]
    busy: list[int] = []

    class Watched(esco_fetch.Pace):
        def hold(self, seconds: float) -> None:
            busy.append(self.active)
            super().hold(seconds)

    with httpx.Client(transport=httpx.MockTransport(lambda r: replies.pop(0))) as http:
        esco_fetch.get_page(http, "occupation", 0, pace=Watched(3))
    assert busy == [1]


def _old_files() -> None:
    esco.ESCO_DIR.mkdir(parents=True, exist_ok=True)
    for name in (esco_install.OCCUPATIONS, esco_install.SKILLS, esco.RELATIONS):
        (esco.ESCO_DIR / name).write_text("conceptUri,preferredLabel\nvecchio,vecchio\n", encoding="utf-8")


def _contents() -> list[str]:
    return [(esco.ESCO_DIR / n).read_text(encoding="utf-8")
            for n in (esco_install.OCCUPATIONS, esco_install.SKILLS, esco.RELATIONS)]


OLD = ["conceptUri,preferredLabel\nvecchio,vecchio\n"] * 3


@pytest.mark.parametrize("kind", ["occupation", "skill"])
def test_counts_that_do_not_match_keep_the_old_files(server: FakeEsco, kind: str) -> None:
    _old_files()
    server.total[kind] = 6  # l'API dichiara una voce che le pagine non danno
    with pytest.raises(EscoDownloadError) as err:
        esco_install.run({})
    assert str(err.value) == esco_install.CHANGED
    assert _contents() == OLD
    assert not (esco.ESCO_DIR / esco_install.STAGING).exists()  # al prossimo giro si ricomincia da capo


def test_a_failed_replacement_puts_every_old_file_back(server: FakeEsco, monkeypatch: pytest.MonkeyPatch) -> None:
    _old_files()
    real = esco_install._replace

    def flaky(source: Path, target: Path) -> None:
        if target.name == esco.RELATIONS and source.name.endswith(".nuovo"):  # l'ultimo file nuovo non entra
            raise PermissionError("file aperto")
        real(source, target)

    monkeypatch.setattr(esco_install, "_replace", flaky)
    with pytest.raises(EscoDownloadError) as err:
        esco_install.run({})
    assert str(err.value) == esco_install.SWAP_FAILED
    assert _contents() == OLD
    assert not list(esco.ESCO_DIR.glob(".*.prima"))


def test_a_backup_left_by_a_crash_comes_back_if_the_file_is_missing(server: FakeEsco) -> None:
    _old_files()
    (esco.ESCO_DIR / esco_install.SKILLS).replace(esco.ESCO_DIR / f".{esco_install.SKILLS}.prima")
    (esco.ESCO_DIR / f".{esco_install.OCCUPATIONS}.prima").write_text("copia inutile", encoding="utf-8")
    assert esco_install.start().state == "ready"  # nulla da scaricare: il file è tornato
    assert _contents() == OLD and not list(esco.ESCO_DIR.glob(".*.prima"))
    assert _tasks() == []


@pytest.mark.parametrize("broken", [b"\xff\xfe rotto", b"a,b\n1,2\n"])  # non UTF-8; senza le colonne ESCO
def test_unreadable_files_can_be_downloaded_again(server: FakeEsco, broken: bytes) -> None:
    esco.ESCO_DIR.mkdir(parents=True)
    (esco.ESCO_DIR / esco_install.OCCUPATIONS).write_bytes(broken)
    (esco.ESCO_DIR / esco_install.SKILLS).write_text("", encoding="utf-8")
    assert esco_install.status() == esco_install.EscoStatus(state="missing", message=esco_install.UNREADABLE)
    assert esco_install.start().state == "downloading"
    tasks.run_pending(ignore_schedule=True, lane=esco_install.LANE)
    assert esco_install.status().state == "ready" and esco.synonyms("cuoco") == ["cuoca"]


def test_one_download_at_a_time(server: FakeEsco) -> None:
    assert esco_install._run_lock.acquire(blocking=False)
    try:
        with pytest.raises(EscoDownloadError, match="già in corso"):
            esco_install.run({})
    finally:
        esco_install._run_lock.release()
    assert server.calls == []


def test_the_download_has_its_own_lane(server: FakeEsco) -> None:
    """Venti minuti di rete non fermano ricerca, CV e controlli della corsia di sfondo."""
    assert tasks.lane_of(esco_install.KIND) == "downloads" and "downloads" in tasks.LANES
    esco_install.start()
    tasks.run_pending(ignore_schedule=True, lane="background")
    assert [t.status for t in _tasks()] == ["queued"] and server.calls == []
    tasks.run_pending(ignore_schedule=True, lane="downloads")
    assert esco_install.status().state == "ready"


def test_status_moves_from_missing_to_downloading_to_ready(server: FakeEsco) -> None:
    assert esco_install.status().state == "missing"
    first, second = esco_install.start(), esco_install.start()  # due clic: un solo scaricamento in coda
    assert first.state == second.state == "downloading" and first.message == "Dati ESCO in scaricamento (0%)."
    assert len(_tasks()) == 1
    tasks.run_pending(ignore_schedule=True, lane=esco_install.LANE)
    assert esco_install.status().state == "ready"
    assert esco_install.start().state == "ready" and len(_tasks()) == 1  # nulla da riscaricare


def test_progress_is_weighted_on_time_and_says_the_minutes(monkeypatch: pytest.MonkeyPatch) -> None:
    reports: list[tuple[int, str]] = []
    monkeypatch.setattr(tasks, "report", lambda p, d: reports.append((p, d)))
    progress = esco_install._Progress({"occupation": 31, "skill": 140}, {"occupation": set(), "skill": set()})
    progress.add("occupation", 6, fetched=False)
    percent, detail = reports[-1]
    share = esco_install.SECONDS["occupation"] / (31 * esco_install.SECONDS["occupation"]
                                                   + 140 * esco_install.SECONDS["skill"])
    assert percent == 2 + int(93 * share)
    assert detail.startswith("Mestieri, pagina 1 di 31 · circa ") and detail.endswith(" minuti")
    left = (30 * esco_install.SECONDS["occupation"] + 140 * esco_install.SECONDS["skill"]) / 60
    assert detail == f"Mestieri, pagina 1 di 31 · circa {int(-(-left // 1))} minuti"
    for page in range(31):
        progress.add("occupation", page, fetched=False)
    for page in range(140):
        progress.add("skill", page, fetched=False)
    assert reports[-1] == (95, "Competenze, pagina 140 di 140 · meno di un minuto")


def test_status_shows_detail_while_downloading(server: FakeEsco, db: Session) -> None:
    esco_install.start()
    task = _tasks()[0]
    db.exec(update(tasks.Task).where(col(tasks.Task.id) == task.id)  # type: ignore[call-overload]
            .values(status="running", progress=40, detail="Mestieri, pagina 7 di 31 · circa 12 minuti"))
    db.commit()
    assert esco_install.status() == esco_install.EscoStatus(
        state="downloading", progress=40, message="Dati ESCO in scaricamento (40%).",
        detail="Mestieri, pagina 7 di 31 · circa 12 minuti")


def test_status_shows_the_error_and_retry_resumes(server: FakeEsco) -> None:
    _pages_only(server, lambda: httpx.ConnectError("giù"))
    esco_install.start()
    tasks.run_pending(ignore_schedule=True, lane=esco_install.LANE)
    failed = esco_install.status()
    assert failed.state == "error" and failed.message == f"{esco_fetch.NO_NETWORK} {esco_install.AUTO_RESUME}"
    server.always = None
    assert esco_install.start().state == "downloading"  # «Riprova»
    tasks.run_pending(ignore_schedule=True, lane=esco_install.LANE)
    assert esco_install.status().state == "ready"


def _tasks() -> list[tasks.Task]:
    with Session(tasks._engine()) as s:
        return list(s.exec(select(tasks.Task).where(tasks.Task.kind == esco_install.KIND)
                           .order_by(col(tasks.Task.created_at))).all())


def _age_last_task(minutes: int) -> None:
    last = _tasks()[-1]
    with Session(tasks._engine()) as s:
        s.exec(update(tasks.Task).where(col(tasks.Task.id) == last.id)  # type: ignore[call-overload]
               .values(updated_at=datetime.now(UTC) - timedelta(minutes=minutes)))
        s.commit()


def _age_state(days: int) -> None:
    path = esco.ESCO_DIR / esco_install.STATE
    state = json.loads(path.read_text(encoding="utf-8"))
    state["checked_at"] = (datetime.now(UTC) - timedelta(days=days)).isoformat()
    path.write_text(json.dumps(state), encoding="utf-8")


def test_periodic_check_only_after_a_download_from_the_app(server: FakeEsco) -> None:
    _old_files()  # installati a mano con lo zip: nessun controllo automatico
    esco_install.poll_esco_update()
    assert _tasks() == []


def test_update_check_only_probes_the_next_versions(server: FakeEsco) -> None:
    esco_install.run({})
    before = (esco.ESCO_DIR / esco_install.OCCUPATIONS).stat().st_mtime_ns
    esco_install.poll_esco_update()
    assert _tasks() == []  # controllato da poco
    _age_state(91)
    esco_install.poll_esco_update()
    esco_install.poll_esco_update()  # già in coda: nessun doppione
    assert [t.payload for t in _tasks()] == [{"check": True}]
    assert esco_install.status() == esco_install.EscoStatus(state="ready", updating=True)  # i dati restano in uso
    server.calls.clear()
    tasks.run_pending(ignore_schedule=True, lane=esco_install.LANE)
    assert server.probes() == ["v1.2.2", "v1.3.0", "v2.0.0"] and server.pages() == []
    assert (esco.ESCO_DIR / esco_install.OCCUPATIONS).stat().st_mtime_ns == before
    esco_install.poll_esco_update()
    assert len(_tasks()) == 1


def test_update_check_downloads_the_next_version(server: FakeEsco) -> None:
    esco_install.run({})
    server.versions["v1.3.0"] = {"occupation": [*OCCUPATIONS, _occ(4, "fornaio", [], ["pane"])],
                                 "skill": [*SKILLS, _skill("pane", "fare il pane")]}
    server.calls.clear()
    assert esco_install.run({"check": True})["version"] == "v1.3.0"
    assert server.probes() == ["v1.2.2", "v1.3.0", "v1.3.1", "v1.4.0", "v2.0.0"]
    assert esco.skill_group("fare il pane") == "fare il pane"
    state = json.loads((esco.ESCO_DIR / esco_install.STATE).read_text(encoding="utf-8"))
    assert state["version"] == "v1.3.0"


def test_a_next_version_with_another_format_is_ignored(server: FakeEsco) -> None:
    esco_install.run({})
    server.versions["v1.2.2"] = {"occupation": [{"uri": 5}], "skill": list(SKILLS)}  # voci senza URI testuale
    assert esco_install.run({"check": True}) == {"changed": False, "version": "v1.2.1"}


def test_a_next_version_with_the_same_count_is_not_newer(server: FakeEsco) -> None:
    """L'API può accettare un nome di versione e ridare gli stessi dati: senza un conto diverso non si riscarica."""
    esco_install.run({})
    server.versions["v1.2.2"] = server.versions["v1.2.1"]
    server.calls.clear()
    assert esco_install.run({"check": True}) == {"changed": False, "version": "v1.2.1"}
    assert server.pages() == []


def test_without_v121_it_starts_from_v120(server: FakeEsco) -> None:
    del server.versions["v1.2.1"]
    assert esco_install.run({})["version"] == "v1.2.0"
    assert server.probes() == ["v1.2.1", "v1.2.0", "v1.2.1", "v1.3.0", "v2.0.0"]
    assert esco_install.status().state == "ready" and esco.occupation_uri("capo cuoco") is None


def test_a_next_version_with_only_new_skills_is_newer(server: FakeEsco) -> None:
    esco_install.run({})
    server.versions["v1.2.2"] = {"occupation": list(OCCUPATIONS), "skill": [*SKILLS, _skill("pane", "fare il pane")]}
    assert esco_install.run({"check": True})["version"] == "v1.2.2"
    assert esco.skill_group("fare il pane") == "fare il pane"


def test_too_many_new_versions_stop_without_downloading(server: FakeEsco) -> None:
    esco_install.run({})
    counter = iter(range(100, 200))

    def any_version(r: httpx.Request) -> httpx.Response | None:  # ogni nome vale, ogni volta con un conto nuovo
        if r.url.params["limit"] != "1":
            return None
        return httpx.Response(200, json={"total": next(counter), "_embedded": {"results": [OCCUPATIONS[0]]}})

    server.always = any_version
    server.calls.clear()
    with pytest.raises(EscoDownloadError) as err:
        esco_install.run({"check": True})
    assert str(err.value) == esco_install.TOO_MANY_VERSIONS and not err.value.temporary
    assert len(server.probes()) == esco_install.MAX_PROBES and server.pages() == []
    assert not (esco.ESCO_DIR / esco_install.STAGING / esco_install.ERROR).exists()  # niente ripresa automatica


def test_backups_are_not_touched_while_a_download_runs(server: FakeEsco) -> None:
    _old_files()
    (esco.ESCO_DIR / esco_install.SKILLS).replace(esco.ESCO_DIR / f".{esco_install.SKILLS}.prima")
    assert esco_install._run_lock.acquire(blocking=False)  # uno scaricamento sta sostituendo i file
    try:
        esco_install.poll_esco_update()
        esco_install.start()
        assert (esco.ESCO_DIR / f".{esco_install.SKILLS}.prima").exists()
    finally:
        esco_install._run_lock.release()
    esco_install.poll_esco_update()
    assert _contents() == OLD


def test_an_unexpected_error_cancels_the_automatic_resume(server: FakeEsco, monkeypatch: pytest.MonkeyPatch) -> None:
    error = esco.ESCO_DIR / esco_install.STAGING / esco_install.ERROR
    error.parent.mkdir(parents=True)
    error.write_text(json.dumps({"failures": 1}), encoding="utf-8")

    def broken(_http: httpx.Client, _check: bool) -> dict[str, Any]:
        raise ValueError("guasto")

    monkeypatch.setattr(esco_install, "_run", broken)
    with pytest.raises(ValueError, match="guasto"):
        esco_install.run({})
    assert not error.exists()


def test_a_failed_check_is_not_repeated_every_minute(server: FakeEsco) -> None:
    esco_install.run({})
    _age_state(91)
    server.always = lambda r: httpx.ConnectError("giù", request=r)
    esco_install.poll_esco_update()
    tasks.run_pending(ignore_schedule=True, lane=esco_install.LANE)
    assert esco_install.status().state == "ready"  # i dati di prima restano in uso
    esco_install.poll_esco_update()
    assert len(_tasks()) == 1


@pytest.mark.parametrize(("value", "seconds"), [("12", 12.0), ("", None), ("domani", None),
                                                ("Mon, 07 Dec 2026 10:00:30 GMT", 30.0)])
def test_retry_after_reads_seconds_and_dates(value: str, seconds: float | None) -> None:
    now = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
    assert esco_fetch.retry_after(value, now=now) == seconds


def test_next_versions() -> None:
    assert esco_fetch.next_versions("v1.2.1") == ["v1.2.2", "v1.3.0", "v2.0.0"]
    assert esco_fetch.next_versions("latest") == []


def test_api_status_and_download(server: FakeEsco, client: TestClient,
                                 normal_user_token_headers: dict[str, str]) -> None:
    url = f"{settings.API_V1_STR}/esco"
    assert client.get(f"{url}/status").status_code == 401
    assert client.get(f"{url}/status", headers=normal_user_token_headers).json()["state"] == "missing"
    started = client.post(f"{url}/download", headers=normal_user_token_headers).json()
    assert started["state"] == "downloading" and started["progress"] == 0
    tasks.run_pending(ignore_schedule=True, lane=esco_install.LANE)
    assert client.get(f"{url}/status", headers=normal_user_token_headers).json() == {
        "state": "ready", "progress": 0, "message": "", "detail": "", "updating": False}
