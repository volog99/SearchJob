"""Velocità del backend (T4, P7–P10): pragma di SQLite, client HTTP condiviso, un'attesa per pagina,
annunci noti caricati una volta per ricerca, task vecchi ripuliti."""

from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import event, text
from sqlmodel import Session, select

from searchjob.ai.providers.anthropic import AnthropicProvider
from searchjob.ai.providers.openai_compat import OpenAICompatProvider
from searchjob.core import tasks
from searchjob.core.db import engine
from searchjob.core.tasks import Task
from searchjob.jobs.dedup import KnownJobs, upsert_jobs
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.base import RawJob
from searchjob.models import User
from searchjob.profiles.models import Profile


def test_sqlite_pragmas() -> None:
    with Session(engine) as s:
        def one(p: str) -> int:
            return int(s.exec(text(f"PRAGMA {p}")).scalar())  # type: ignore[call-overload]
        assert one("synchronous") == 1  # NORMAL: sicuro con WAL, molto più veloce di FULL
        assert one("busy_timeout") >= 5000
        assert one("temp_store") == 2  # MEMORY
        assert one("cache_size") <= -16000  # almeno 16 MB


def test_ai_providers_share_one_http_client() -> None:
    assert AnthropicProvider("a")._client is AnthropicProvider("b")._client
    one = OpenAICompatProvider("https://x.it", "k", is_local=False)
    two = OpenAICompatProvider("https://y.it", None, is_local=False)
    assert one._client is two._client
    assert OpenAICompatProvider("http://localhost", None, is_local=True)._client is not one._client  # attesa più lunga


class _Counting(jsonld.DomainRateLimiter):
    def __init__(self) -> None:
        super().__init__(0)
        self.calls: list[str] = []

    def wait(self, url: str) -> None:
        self.calls.append(url)


def test_jsonld_waits_once_per_page(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from searchjob.jobs.models import Source
    from searchjob.jobs.sources import SearchQuery, get_adapter

    counting = _Counting()
    monkeypatch.setattr(jsonld, "limiter", counting)
    url = "https://esempio.it/lavora/magazziniere"
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404 if "robots" in str(r.url)
                                                                                 or "sitemap" in str(r.url)
                                                                                 else 200, text="<html></html>")))
    source = Source(profile_id=__import__("uuid").uuid4(), kind="jsonld", config={"url": url})
    get_adapter("jsonld").fetch(source, SearchQuery(), client=client)
    assert counting.calls.count(url) == 1


def _raw(title: str, ext: str) -> RawJob:
    return RawJob(source_kind="adzuna", external_id=ext, title=title, company="Finta Srl",
                  location="Bergamo", url=f"https://www.adzuna.it/land/ad/{ext}", fetched_at=datetime.now(UTC))


def test_known_jobs_loaded_once_per_search(db: Session) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Velocità")
    db.add(profile)
    db.commit()
    upsert_jobs(db, profile, [_raw("Saldatore", "1")])
    selects: list[str] = []

    def count(_c, _cur, statement, *_a) -> None:  # type: ignore[no-untyped-def]
        if statement.lstrip().upper().startswith("SELECT") and "WHERE job.profile_id" in statement:
            selects.append(statement)

    event.listen(engine, "before_cursor_execute", count)
    try:
        known = KnownJobs()
        upsert_jobs(db, profile, [_raw("Magazziniere", "2")], known=known)
        upsert_jobs(db, profile, [_raw("Magazziniere", "2"), _raw("Cuoco", "3")], known=known)
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert len(selects) == 1
    from searchjob.jobs.models import Job

    jobs = db.exec(select(Job).where(Job.profile_id == profile.id)).all()
    assert len(jobs) == 3  # il doppione della seconda fonte resta unito


def test_old_finished_tasks_are_pruned(db: Session) -> None:
    old = datetime.now(UTC) - timedelta(days=31)
    kept = Task(kind="prova", status="queued", payload={}, updated_at=old)
    gone = Task(kind="prova", status="done", payload={}, updated_at=old)
    fresh = Task(kind="prova", status="done", payload={})
    db.add_all([kept, gone, fresh])
    db.commit()
    ids = (kept.id, gone.id, fresh.id)
    assert tasks.prune_finished(days=30) >= 1
    db.expire_all()
    left = {t.id for t in db.exec(select(Task).where(Task.id.in_(ids))).all()}  # type: ignore[attr-defined]
    assert left == {kept.id, fresh.id}


def test_pdf_tables_open_the_file_once(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import io

    import pdfplumber
    from pypdf import PdfReader, PdfWriter

    from searchjob.documents.readers.pdf import read_pdf
    from tests.utils.docs import make_pdf

    page = PdfReader(io.BytesIO(make_pdf(["Marco Bianchi", "Carrellista a Bergamo dal 2022 con patentino"]))).pages[0]
    writer = PdfWriter()
    for _ in range(3):
        writer.add_page(page)
    out = io.BytesIO()
    writer.write(out)
    opened: list[int] = []
    real = pdfplumber.open

    def counting(*a, **k):  # type: ignore[no-untyped-def]
        opened.append(1)
        return real(*a, **k)

    monkeypatch.setattr(pdfplumber, "open", counting)
    result = read_pdf(out.getvalue())
    assert len(result.pages) == 3
    assert len(opened) == 1  # non una volta per pagina (P11)
