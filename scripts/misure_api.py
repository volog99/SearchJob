"""Misure «prima» della pulizia (piano 2026-12-06-pulizia, tappa 0): tempo di una ricerca e di una valutazione di
lotto con provider e fonte finti, p95 su N chiamate per endpoint principale, righe per cartella.
Uso: cd backend && uv run python ../scripts/misure_api.py [--calls 50] [--jobs 40] [--giri 6] [--righe]
Database in una cartella temporanea, mai `data/`; nessuna rete, nessun token. Stampa una tabella Markdown."""

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ENDPOINTS = ["/profiles/", "/profiles/{id}/jobs", "/profiles/{id}/applications", "/profiles/{id}/sources",
             "/profiles/{id}/notifications", "/profiles/{id}/insights", "/settings/app",
             "/utils/health-check/"]


def percentile(values: list[float], pct: float) -> float:
    """Percentile «nearest rank»; senza dati 0."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, -(-len(ordered) * pct // 100))
    return ordered[int(rank) - 1]


def count_lines(files: list[str], root: Path) -> dict[str, int]:
    """Righe per cartella di primo livello ('.' per i file nella radice); file sparito o illeggibile = saltato."""
    out: dict[str, int] = {}
    for name in files:
        try:
            lines = (root / name).read_bytes().count(b"\n")
        except OSError:
            continue
        if not lines:
            continue
        folder = name.split("/", 1)[0] if "/" in name else "."
        out[folder] = out.get(folder, 0) + lines
    return out


def tracked_lines() -> dict[str, int]:
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True,
                           encoding="utf-8").stdout.splitlines()
    return dict(sorted(count_lines(files, ROOT).items(), key=lambda kv: -kv[1]))


def _prepare_env() -> None:
    folder = tempfile.mkdtemp(prefix="searchjob-misure-")
    os.environ.setdefault("SEARCHJOB_TEST_DIR", folder)
    os.environ.setdefault("DATABASE_URL", f"sqlite:///{Path(folder, 'misure.db').as_posix()}")
    for key, value in {"START_WORKER": "false", "ROUTING_ENABLED": "false", "SOURCES_ONLINE": "false",
                       "SERVER_LOG": "false", "SECRET_KEY": "misure-secret-key-solo-finta-0123456789",
                       "FIRST_SUPERUSER": "admin@example.com",
                       "FIRST_SUPERUSER_PASSWORD": "password-di-prova-123",
                       "FASTAPI_ENV": "development"}.items():
        os.environ.setdefault(key, value)
    backend = str(ROOT / "backend")
    if backend not in sys.path:
        sys.path.insert(0, backend)


def run(*, calls: int = 50, jobs: int = 40, rounds: int = 1) -> dict[str, Any]:
    """Con `rounds` > 1 la ricerca si ripete nello stesso processo con annunci nuovi a ogni giro: il primo giro è
    «a freddo» (`search_s`), la mediana degli altri è «a caldo» (`search_warm_s`)."""
    if calls < 1 or jobs < 1 or rounds < 1:
        raise ValueError("calls, jobs e rounds devono essere almeno 1")
    _prepare_env()
    from datetime import UTC, datetime

    import httpx
    from fastapi.testclient import TestClient
    from sqlmodel import Session, SQLModel, select

    from searchjob.ai import runner
    from searchjob.ai.models import ProviderConnection
    from searchjob.ai.providers.base import Completion, Usage
    from searchjob.core.config import settings
    from searchjob.core.db import engine, init_db
    from searchjob.jobs import search
    from searchjob.jobs.models import Job, Source
    from searchjob.jobs.score import score_batch
    from searchjob.jobs.sources import register_adapter
    from searchjob.jobs.sources.base import RawJob
    from searchjob.main import app
    from searchjob.models import User
    from searchjob.profiles.models import Profile
    from tests.fakes.fake_provider import FakeProvider

    class Scorer(FakeProvider):
        """Risponde a ogni lotto con tutti gli id, all'approfondita con un esito fisso."""

        def __init__(self) -> None:
            super().__init__([], name="anthropic")

        def complete(self, messages: list[dict], *, model: str, system: str | None = None, **_: Any) -> Any:
            payload = json.loads(messages[-1]["content"])
            if "annunci" in payload:
                results = [{"id": a["id"], "fit": 60, "pros": [], "gaps": [], "scam_flags": []}
                           for a in payload["annunci"]]
                return Completion(json.dumps({"results": results}), Usage(10, 10), model)
            return Completion(json.dumps({"posting": {}, "fit": 60, "pros": [], "gaps": [], "scam_flags": []}),
                              Usage(10, 10), model)

    class Adapter:
        kind = "misura_finta"
        turn = 0  # a ogni giro annunci diversi: niente doppioni con il giro prima

        def fetch(self, source: Source, query: Any, *, client: httpx.Client) -> list[RawJob]:
            now = datetime.now(UTC)
            tag = [str(i) if self.turn == 0 else f"{self.turn}-{i}" for i in range(jobs)]
            return [RawJob(source_kind=self.kind, fetched_at=now, title=f"Magazziniere {t}",
                           company=f"Azienda {t}", location="Bergamo", url=f"https://finto.example/j/{t}",
                           description="Carico e scarico merci, turni su due giorni.") for t in tag]

    SQLModel.metadata.create_all(engine)
    suffix = uuid.uuid4().hex[:6]
    with Session(engine) as db:
        init_db(db)
        owner = db.exec(select(User)).first()
        assert owner is not None
        profile = Profile(owner_id=owner.id, name=f"Misure {suffix}",
                          preferences={"roles_wanted": ["Magazziniere"], "zone": "Bergamo", "radius_km": 30})
        db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud-finto")])
        db.commit()
        original_factory, original_dead = runner.provider_factory, search.link_dead
        runner.provider_factory = lambda conn: Scorer()
        search.link_dead = lambda url, client=None: False
        try:
            adapter = Adapter()
            register_adapter(adapter)
            db.add(Source(profile_id=profile.id, kind=Adapter.kind, status="attiva"))
            db.commit()
            times = []
            for adapter.turn in range(rounds):
                t0 = time.perf_counter()
                search.run_search(db, profile)
                times.append(time.perf_counter() - t0)
            search_s = times[0]
            warm = round(statistics.median(times[1:]), 3) if rounds > 1 else None
            batch = [Job(profile_id=profile.id, source="adzuna",
                         data={"title": f"Addetto {i}", "company": f"Ditta {i}", "description": "Carico merci"})
                     for i in range(jobs)]
            db.add_all(batch)
            db.commit()
            t0 = time.perf_counter()
            score_batch(db, profile, batch)
            batch_s = time.perf_counter() - t0
        finally:
            runner.provider_factory, search.link_dead = original_factory, original_dead
        pid = str(profile.id)

    endpoints: dict[str, dict[str, float]] = {}
    with TestClient(app) as client:
        r = client.post(f"{settings.API_V1_STR}/login/access-token",
                        data={"username": settings.FIRST_SUPERUSER, "password": settings.FIRST_SUPERUSER_PASSWORD})
        headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        for template in ENDPOINTS:
            url = settings.API_V1_STR + template.replace("{id}", pid)
            times, errors = [], 0
            for _ in range(calls):
                t0 = time.perf_counter()
                resp = client.get(url, headers=headers)
                times.append((time.perf_counter() - t0) * 1000)
                errors += resp.status_code >= 400
            endpoints[template] = {"n": calls, "median_ms": round(statistics.median(times), 1),
                                   "p95_ms": round(percentile(times, 95), 1), "errors": errors}
    return {"search_s": round(search_s, 3), "search_warm_s": warm, "batch_s": round(batch_s, 3),
            "endpoints": endpoints}


def format_markdown(result: dict[str, Any]) -> str:
    lines = [f"- Ricerca completa (fonte e provider finti): {result['search_s']:.2f} s",
             *([f"- Ricerca a caldo (mediana dei giri dopo il primo): {result['search_warm_s']:.3f} s"]
               if result.get("search_warm_s") is not None else []),
             f"- Valutazione di un lotto di annunci (provider finto): {result['batch_s']:.2f} s", "",
             "| Endpoint | Chiamate | Mediana ms | p95 ms | Errori |", "|---|---|---|---|---|"]
    for name, s in result["endpoints"].items():
        lines.append(f"| {name} | {s['n']} | {s['median_ms']:.1f} | {s['p95_ms']:.1f} | {s['errors']} |")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calls", type=int, default=50)
    parser.add_argument("--jobs", type=int, default=40)
    parser.add_argument("--giri", type=int, default=1, help="ricerche nello stesso processo (oltre 1: a caldo)")
    parser.add_argument("--righe", action="store_true", help="stampa solo le righe per cartella")
    args = parser.parse_args()
    if args.righe:
        rows = [f"| {folder} | {n} |" for folder, n in tracked_lines().items()]
        sys.stdout.write("\n".join(["| Cartella | Righe |", "|---|---|", *rows]) + "\n")
        return
    sys.stdout.write(format_markdown(run(calls=args.calls, jobs=args.jobs, rounds=args.giri)) + "\n")


if __name__ == "__main__":
    main()
