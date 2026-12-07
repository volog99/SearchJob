import json
import uuid
from pathlib import Path

import pytest
from sqlmodel import Session, col, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.jobs import contacts
from searchjob.jobs.contacts import (
    ContactIn,
    apply_hint,
    company_site_contacts,
    extract_contacts,
    linkedin_search_link,
    save_contacts,
    strip_contacts,
    strip_people,
)
from searchjob.jobs.learning import record_discard
from searchjob.jobs.models import Job, JobContact, JobMatch
from searchjob.jobs.score import score_batch
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

FIX = Path(__file__).parents[1] / "fixtures" / "sources"


def _values(found: list[ContactIn], kind: str) -> list[str]:
    return [c.value for c in found if c.kind == kind]


@pytest.mark.parametrize("text", ["Scrivi a selezione [at] dittafinta [dot] it", "selezione (at) dittafinta (dot) it",
                                  "selezione@dittafinta.it", "selezione [@] dittafinta [.] it"])
def test_obfuscated_emails(text: str) -> None:
    assert _values(extract_contacts(text, ""), "email") == ["selezione@dittafinta.it"]


def test_cloudflare_protected_email() -> None:
    html = (FIX / "company_contacts.html").read_text(encoding="utf-8")
    assert "info@dittafinta.it" in _values(extract_contacts("", html), "email")


@pytest.mark.parametrize(("text", "expected"), [
    ("Chiamare il +39 347 1234567", "+393471234567"),
    ("tel. 035 123456", "+39035123456"),
    ("cell 3471234567 dalle 9", "+393471234567"),
    ("tel: 02-12345678", "+390212345678"),
])
def test_italian_phones(text: str, expected: str) -> None:
    assert _values(extract_contacts(text, ""), "phone") == [expected]


@pytest.mark.parametrize("text", ["P.IVA 01234567890", "Partita IVA: 01234567890", "C.F. 01234567890",
                                  "REA BG-123456", "Codice fiscale 80012345678"])
def test_vat_and_tax_codes_are_not_phones(text: str) -> None:
    assert _values(extract_contacts(text, ""), "phone") == []


def test_person_and_form() -> None:
    html = '<a href="/candidati?id=3">Candidati ora</a>'
    found = extract_contacts("Referente: Giulia Rossi. Inviare CV.", html, base="https://dittafinta.it/j/3")
    assert _values(found, "person") == ["Giulia Rossi"]
    assert _values(found, "form") == ["https://dittafinta.it/candidati?id=3"]


def test_company_site_reads_jobs_and_contacts_pages_only() -> None:
    pages = {"https://dittafinta.it/": "company_home.html", "https://dittafinta.it/lavora-con-noi": "company_jobs.html",
             "https://dittafinta.it/contatti": "company_contacts.html"}
    asked: list[str] = []

    def fetch(url: str) -> str:
        asked.append(url)
        return (FIX / pages[url]).read_text(encoding="utf-8") if url in pages else ""

    found = company_site_contacts("dittafinta.it", fetch)
    assert "https://dittafinta.it/privato" not in asked and "https://dittafinta.it/chi-siamo" not in asked
    assert set(_values(found, "email")) == {"selezione@dittafinta.it", "info@dittafinta.it"}
    assert "Giulia Rossi" in _values(found, "person")
    assert all(c.origin == "sito_azienda" for c in found)


def test_company_site_robots_refusal_is_skipped() -> None:
    def fetch(url: str) -> str:
        raise PermissionError("robots")

    assert company_site_contacts("dittafinta.it", fetch) == []


def test_linkedin_link_built_never_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(contacts, "fetch_page", lambda *a, **k: pytest.fail("LinkedIn non si legge"))
    link = linkedin_search_link("Ditta Finta S.r.l.", "Bergamo")
    assert link.startswith("https://www.linkedin.com/search/results/people/?keywords=")
    assert "HR" in link and "Ditta+Finta" in link and "Bergamo" in link


def test_apply_hint() -> None:
    assert apply_hint([ContactIn(kind="form", value="https://portale.it/candidati")]) == "Candidatura solo dal portale"
    assert apply_hint([ContactIn(kind="email", value="a@b.it")]) is None


def test_strip_contacts() -> None:
    out = strip_contacts("Scrivi a giulia.rossi@dittafinta.it o chiama 347 1234567 (P.IVA 01234567890)")
    assert "giulia" not in out and "347" not in out and "[contatto]" in out


# --- archiviazione e payload dell'AI ---------------------------------------------------------------------

@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Contatti {uuid.uuid4().hex[:12]}")
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _job(db: Session, profile: Profile) -> Job:
    job = Job(profile_id=profile.id, source="recipe_page", url="https://dittafinta.it/j/1",
              data={"title": "Magazziniere", "company": "Ditta Finta",
                    "description": "Referente: Giulia Rossi. CV a giulia.rossi@dittafinta.it, tel 347 1234567"})
    db.add(job)
    db.commit()
    return job


def test_discard_deletes_contacts(db: Session, profile: Profile) -> None:
    job = _job(db, profile)
    saved = save_contacts(db, job)
    assert {c.kind for c in saved} >= {"email", "phone", "person"}
    match = JobMatch(job_id=job.id, profile_id=profile.id)
    db.add(match)
    db.commit()
    record_discard(db, match, "lontano", None)
    assert db.exec(select(JobContact).where(JobContact.job_id == job.id)).all() == []


def test_job_deletion_cascades(db: Session, profile: Profile) -> None:
    job = _job(db, profile)
    save_contacts(db, job)
    db.delete(job)
    db.commit()
    assert db.exec(select(JobContact).where(JobContact.job_id == job.id)).all() == []


def test_contacts_not_in_provider_payload(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    job = _job(db, profile)
    fake = FakeProvider([json.dumps({"results": [{"id": "1", "fit": 70, "pros": [], "gaps": [], "scam_flags": []}]})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    score_batch(db, profile, [job])
    sent = json.dumps(fake.calls[0]["messages"])
    assert "giulia.rossi" not in sent and "1234567" not in sent and "Giulia Rossi" not in sent


def test_company_site_unreachable_is_empty_not_500() -> None:
    """B16: «Trova contatti» con il sito dell'azienda che non risponde: nessun contatto, nessun errore."""
    import httpx

    def down(url: str) -> str:
        raise httpx.ConnectTimeout("nessuna risposta")

    assert company_site_contacts("dittafinta.it", down) == []

    def half(url: str) -> str:
        if url.endswith("/"):
            return '<a href="/lavora-con-noi">Lavora con noi</a>'
        raise httpx.ReadTimeout("lenta")

    assert company_site_contacts("dittafinta.it", half) == []


# --- lotto della ricerca: un SAVEPOINT per annuncio, un solo commit (pulizia 5a) ----------------------------

def _named_job(db: Session, profile: Profile, name: str) -> Job:
    job = Job(profile_id=profile.id, source="recipe_page", url=f"https://{name}.it/j/1",
              data={"title": "Magazziniere", "company": name.title(), "description": f"CV a hr@{name}.it"})
    db.add(job)
    db.commit()
    return job


def _saved(db: Session, profile: Profile) -> tuple[set[str], set[str]]:
    """Email salvate davvero (lette da un'altra sessione): contatti degli annunci e rubrica del profilo."""
    from searchjob.contacts.models import Contact

    mine = select(Job.id).where(Job.profile_id == profile.id)
    with Session(db.get_bind()) as other:
        saved = {c.value for c in other.exec(select(JobContact).where(JobContact.kind == "email",
                                                                      col(JobContact.job_id).in_(mine)))}
        book = {c.email or "" for c in other.exec(select(Contact).where(Contact.profile_id == profile.id))}
    return saved, book


def _broken_book(monkeypatch: pytest.MonkeyPatch, word: str) -> None:
    from searchjob.contacts import ingest

    real = ingest.upsert_contact

    def broken(session, profile_id, data, link, **kw):  # type: ignore[no-untyped-def]
        contact = real(session, profile_id, data, link, **kw)  # a metà: contatto e collegamento già scritti
        if word in (data.email or ""):
            raise ValueError("rubrica non disponibile")
        return contact

    monkeypatch.setattr(ingest, "upsert_contact", broken)


def test_batch_failing_job_keeps_the_others(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    jobs = [_named_job(db, profile, n) for n in ("alfa", "beta", "gamma")]
    real = contacts.extract_contacts

    def broken(text: str, html: str, *, base: str | None = None) -> list[ContactIn]:
        if "beta" in text:
            raise RuntimeError("annuncio illeggibile")
        return real(text, html, base=base)

    monkeypatch.setattr(contacts, "extract_contacts", broken)
    assert contacts.save_contacts_batch(db, jobs) == contacts.BatchResult(failed=1, book_failed=0)
    assert _saved(db, profile) == ({"hr@alfa.it", "hr@gamma.it"}, {"hr@alfa.it", "hr@gamma.it"})


def test_batch_book_failure_keeps_the_job_contacts(db: Session, profile: Profile,
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisione #207: un errore della rubrica non cancella email, telefono e modulo dell'annuncio."""
    jobs = [_named_job(db, profile, n) for n in ("alfa", "beta", "gamma")]
    _broken_book(monkeypatch, "beta")
    assert contacts.save_contacts_batch(db, jobs) == contacts.BatchResult(failed=0, book_failed=1)
    assert _saved(db, profile) == ({"hr@alfa.it", "hr@beta.it", "hr@gamma.it"}, {"hr@alfa.it", "hr@gamma.it"})


def test_single_save_book_failure_keeps_the_job_contacts(db: Session, profile: Profile,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    """Importazione manuale (`save_contacts`): la rubrica che fallisce non toglie i contatti dell'annuncio."""
    job = _named_job(db, profile, "beta")
    _broken_book(monkeypatch, "beta")
    assert [r.value for r in save_contacts(db, job)] == ["hr@beta.it"]
    assert _saved(db, profile) == ({"hr@beta.it"}, set())


def test_batch_extracts_before_taking_the_write_lock(db: Session, profile: Profile,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisione #207, giro 3: l'estrazione (lettura del testo) avviene fuori dalla transazione, così il blocco della
    scrittura dura solo le scritture."""
    jobs = [_named_job(db, profile, n) for n in ("alfa", "beta", "gamma")]
    raw = db.connection().connection.dbapi_connection
    assert raw is not None
    real, inside = contacts.extract_contacts, []

    def spy(text: str, html: str, *, base: str | None = None) -> list[ContactIn]:
        inside.append(raw.in_transaction)
        return real(text, html, base=base)

    monkeypatch.setattr(contacts, "extract_contacts", spy)
    assert contacts.save_contacts_batch(db, jobs) == contacts.BatchResult(failed=0, book_failed=0)
    assert inside == [False, False, False]


def test_batch_with_the_database_locked_by_another_process(db: Session, profile: Profile) -> None:
    """Revisione #207, giro 3: blocco vero da un secondo collegamento. BEGIN IMMEDIATE non riesce: il lotto conta tutti
    gli annunci come non salvati senza far fallire la ricerca, e la sessione resta usabile."""
    import sqlite3

    jobs = [_named_job(db, profile, n) for n in ("alfa", "beta", "gamma")]
    raw = db.connection().connection.dbapi_connection
    assert raw is not None
    blocker = sqlite3.connect(db.get_bind().url.database or "", isolation_level=None)
    try:
        raw.execute("PRAGMA busy_timeout=50")  # attesa corta: il blocco non si libera durante il test
        blocker.execute("BEGIN IMMEDIATE")  # un altro processo ha la scrittura
        assert contacts.save_contacts_batch(db, jobs) == contacts.BatchResult(failed=3, book_failed=0)
        blocker.execute("ROLLBACK")
        assert _saved(db, profile)[0] == set()
        assert contacts.save_contacts_batch(db, jobs) == contacts.BatchResult(failed=0, book_failed=0)
    finally:
        raw.execute("PRAGMA busy_timeout=30000")
        blocker.close()
    assert _saved(db, profile)[0] == {"hr@alfa.it", "hr@beta.it", "hr@gamma.it"}


def _dirty_jobs(db: Session, profile: Profile) -> list[Job]:
    """Come in `_pipeline`: annunci scaduti dal commit di `upsert_jobs` e uno segnato non attivo senza commit."""
    jobs = [_named_job(db, profile, n) for n in ("alfa", "beta", "gamma")]
    jobs[0].active = False
    db.add(jobs[0])
    return jobs


def _active(db: Session, job_id: object) -> bool:
    with Session(db.get_bind()) as other:
        job = other.get(Job, job_id)
        assert job is not None
        return job.active


def test_batch_with_pending_changes_takes_the_write_lock_once(db: Session, profile: Profile) -> None:
    """Revisione #207, giro 4: l'estrazione legge annunci scaduti; senza `no_autoflush` la modifica in sospeso
    partirebbe lì con un BEGIN normale e `_begin` non manderebbe più BEGIN IMMEDIATE."""
    jobs = _dirty_jobs(db, profile)
    raw = db.connection().connection.dbapi_connection
    assert raw is not None
    statements: list[str] = []
    raw.set_trace_callback(statements.append)
    try:
        assert contacts.save_contacts_batch(db, jobs) == contacts.BatchResult(failed=0, book_failed=0)
    finally:
        raw.set_trace_callback(None)
    words = [s.split()[0].upper() for s in statements if s.strip()]
    assert [w for w in words if w in ("BEGIN", "COMMIT", "ROLLBACK")] == ["BEGIN", "COMMIT"]
    begin = words.index("BEGIN")
    assert " ".join(statements[begin].split()).upper() == "BEGIN IMMEDIATE"
    assert set(words[:begin]) <= {"SELECT"} and "UPDATE" in words[begin:]  # la modifica parte dentro il lotto
    assert _active(db, jobs[0].id) is False


def test_batch_locked_with_pending_changes_keeps_them(db: Session, profile: Profile) -> None:
    """Giro 4, con blocco vero: nessuna eccezione, sessione usabile e la modifica in sospeso non si perde: resta nella
    sessione e la scrive il commit successivo di chi chiama."""
    import sqlite3

    jobs = _dirty_jobs(db, profile)
    raw = db.connection().connection.dbapi_connection
    assert raw is not None
    blocker = sqlite3.connect(db.get_bind().url.database or "", isolation_level=None)
    try:
        raw.execute("PRAGMA busy_timeout=50")
        blocker.execute("BEGIN IMMEDIATE")
        assert contacts.save_contacts_batch(db, jobs) == contacts.BatchResult(failed=3, book_failed=0)
        blocker.execute("ROLLBACK")
        assert jobs[0] in db.dirty
        db.commit()
    finally:
        raw.execute("PRAGMA busy_timeout=30000")
        blocker.close()
    assert _active(db, jobs[0].id) is False
    assert _saved(db, profile)[0] == set()


def test_batch_is_one_sqlite_transaction(db: Session, profile: Profile) -> None:
    """Revisione #207: commit veri di SQLite, letti dal driver. Con pysqlite un SAVEPOINT aperto fuori da una
    transazione la apre lui e il suo RELEASE vale COMMIT: il lotto apre prima la transazione. Giro 2: BEGIN IMMEDIATE,
    prima di ogni lettura; un BEGIN DEFERRED fisserebbe lo snapshot alla prima SELECT e un commit di un altro processo
    darebbe SQLITE_BUSY_SNAPSHOT alla prima scrittura, senza attesa, perdendo i contatti di tutto il lotto."""
    jobs = [_named_job(db, profile, n) for n in ("alfa", "beta", "gamma")]
    raw = db.connection().connection.dbapi_connection
    assert raw is not None
    statements: list[str] = []
    raw.set_trace_callback(statements.append)
    try:
        assert contacts.save_contacts_batch(db, jobs) == contacts.BatchResult(failed=0, book_failed=0)
    finally:
        raw.set_trace_callback(None)
    words = [s.split()[0].upper() for s in statements if s.strip()]
    assert [w for w in words if w in ("BEGIN", "COMMIT", "ROLLBACK")] == ["BEGIN", "COMMIT"]
    begin = words.index("BEGIN")
    assert " ".join(statements[begin].split()).upper() == "BEGIN IMMEDIATE"  # scrittura presa prima di ogni lettura
    assert set(words[:begin]) <= {"SELECT"}  # giro 3: prima solo le letture dell'estrazione, fuori dalla transazione
    assert words.index("BEGIN") < words.index("SAVEPOINT") and words[-1] == "COMMIT"
    assert len(db.exec(select(JobContact).where(col(JobContact.job_id).in_([j.id for j in jobs]))).all()) == 3


def test_batch_with_empty_profile_and_job_does_not_break(db: Session) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    empty = Profile(owner_id=owner.id, name=f"Vuoto {uuid.uuid4().hex[:12]}", preferences={}, sheet={})
    db.add(empty)
    db.commit()
    job = Job(profile_id=empty.id, data={})
    db.add(job)
    db.commit()
    assert contacts.save_contacts_batch(db, []) == contacts.BatchResult(failed=0, book_failed=0)
    assert contacts.save_contacts_batch(db, [job]) == contacts.BatchResult(failed=0, book_failed=0)
    assert db.exec(select(JobContact).where(JobContact.job_id == job.id)).all() == []


# --- legame esplicito email↔referente (spec dell'invio automatico §4.2) ---

@pytest.mark.parametrize(("text", "email"), [
    ("Referente: Giulia Rossi (giulia.rossi@dittafinta.it)", "giulia.rossi@dittafinta.it"),
    ("Referente: Mario Bianchi - email: m.bianchi@dittafinta.it", "m.bianchi@dittafinta.it"),
    ("Responsabile selezione: Mario Bianchi <selezione.mb@dittafinta.it>", "selezione.mb@dittafinta.it"),
    ("Referente: Giulia Rossi. CV a giulia.rossi@dittafinta.it", "giulia.rossi@dittafinta.it"),  # l'indirizzo è il nome
    ("Referente: Giulia Rossi. Scrivere a rossi_giulia@dittafinta.it", "rossi_giulia@dittafinta.it"),
])
def test_referent_linked_to_email(text: str, email: str) -> None:
    people = [c for c in extract_contacts(text, "") if c.kind == "person"]
    assert [p.person_email for p in people] == [email]


@pytest.mark.parametrize("text", [
    "Referente: Giulia Rossi. Inviare il CV a selezione@dittafinta.it",  # casella generica in un'altra frase
    "Referente: Giulia Rossi\nPer informazioni: giulia@dittafinta.it",  # altra riga, solo il nome
    "Referente: Giulia Rossi. CV a rossi.mario@dittafinta.it",  # stesso cognome, persona diversa
    "Referente: Giulia Rossi, inviare il CV a hr@dittafinta.it",  # vicina ma non sua: c'è un verbo in mezzo
    "Referente: Giulia Rossi",  # nessuna email
])
def test_referent_without_explicit_link(text: str) -> None:
    people = [c for c in extract_contacts(text, "") if c.kind == "person"]
    assert people and all(p.person_email is None for p in people)


@pytest.mark.parametrize(("text", "email"), [
    ("Referente: Giulia Rossi Email: giulia.rossi@dittafinta.it", "giulia.rossi@dittafinta.it"),
    ("Referente: Giulia Rossi Tel 347 1234567", None),
    ("Referente: Giulia Rossi Cell: 347 1234567", None),
    ("Referente: Giulia Rossi\nPer informazioni: info@dittafinta.it", None),  # il nome non va a capo
])
def test_referent_name_stops_at_labels_and_line_end(text: str, email: str | None) -> None:
    people = [c for c in extract_contacts(text, "") if c.kind == "person"]
    assert [(p.value, p.person_email) for p in people] == [("Giulia Rossi", email)]


def test_saved_referent_keeps_the_link(db: Session, profile: Profile) -> None:
    job = Job(profile_id=profile.id, source="recipe_page", url="https://dittafinta.it/j/9",
              data={"title": "Magazziniere", "company": "Ditta Finta",
                    "description": "Referente: Giulia Rossi (giulia.rossi@dittafinta.it). Altre info: info@dittafinta.it"})
    db.add(job)
    db.commit()
    rows = save_contacts(db, job)
    person = next(r for r in rows if r.kind == "person")
    assert person.value == "Giulia Rossi" and person.person_email == "giulia.rossi@dittafinta.it"
    assert all(r.person_email is None for r in rows if r.kind != "person")


def test_person_name_with_non_breaking_space() -> None:
    text = "Referente: Giulia\xa0Rossi"
    assert _values(extract_contacts(text, ""), "person") == ["Giulia\xa0Rossi"]
    assert strip_people(text) == "Referente: [referente]"


@pytest.mark.parametrize("label", ["Fax", "WhatsApp", "Mobile", "Pec", "Recapito", "Telef"])
def test_referent_name_stops_before_other_labels(label: str) -> None:
    assert _values(extract_contacts(f"Referente: Giulia Rossi {label}: 02 1234567", ""), "person") == ["Giulia Rossi"]
