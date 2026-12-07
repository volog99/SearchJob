import uuid
from datetime import UTC, datetime

from sqlmodel import Session, select

from searchjob.jobs.dedup import (
    canonical_key,
    merge,
    native_id,
    near_duplicate,
    same_job,
    simhash,
    upsert_jobs,
)
from searchjob.jobs.models import Job, JobPosting
from searchjob.jobs.sources.base import RawJob
from searchjob.models import User
from searchjob.profiles.models import Profile

LONG = ("Cerchiamo un magazziniere con esperienza nella movimentazione merci con carrello elevatore, "
        "gestione delle bolle di carico e scarico, inventario periodico e preparazione ordini con palmare. "
        "Si offre contratto a tempo determinato con possibilità di proroga, turni dal lunedì al venerdì.")


def _raw(kind: str, **kw: object) -> RawJob:
    return RawJob(source_kind=kind, fetched_at=datetime.now(UTC), **kw)  # type: ignore[arg-type]


def test_tracking_params_ignored() -> None:
    a = "https://www.esempio.it/lavora/magazziniere/?utm_source=x&ref=y"
    b = "http://esempio.it/lavora/magazziniere/apply?gh_src=abc"
    assert canonical_key(a) == canonical_key(b) == "esempio.it/lavora/magazziniere"
    assert canonical_key("https://job-boards.eu.greenhouse.io/acme/jobs/123") == "greenhouse.io/acme/jobs/123"
    assert canonical_key("https://acme.wd3.myworkdayjobs.com/it-IT/Careers/job/Milano/Operaio_R-1234") == \
        "workday:acme:r-1234"
    assert canonical_key("https://jobs.smartrecruiters.com/Acme/743999912345678-operaio?trid=1") == \
        "smartrecruiters:743999912345678"
    assert native_id("https://www.linkedin.com/comm/jobs/view/4012345678/?trk=a") == "linkedin:4012345678"
    assert native_id("https://it.indeed.com/rc/clk?jk=a1b2c3&from=ja") == "indeed:a1b2c3"
    assert native_id("https://www.infojobs.it/bg/x/of-i7a1b2c?u=1") is None  # chiuso a fine 2025
    assert native_id("https://www.glassdoor.it/partner/jobListing.htm?jobListingId=987654") == "glassdoor:987654"
    assert native_id(None) is None and canonical_key(None) is None and canonical_key("") is None


def test_aggregator_url_not_used_as_identity() -> None:
    assert canonical_key("https://www.adzuna.it/land/ad/4400001?se=x") is None
    assert canonical_key("https://it.jooble.org/desc/991234") is None
    a = JobPosting(title="Magazziniere", company="Alfa", url="https://www.adzuna.it/land/ad/1")
    b = JobPosting(title="Contabile", company="Beta", url="https://www.adzuna.it/land/ad/1")
    assert not same_job(a, b)


def test_different_jobs_same_company_kept() -> None:
    a = JobPosting(title="Magazziniere", company="Logistica Finta Srl", comune="Bergamo")
    b = JobPosting(title="Impiegato amministrativo", company="Logistica Finta Srl", comune="Bergamo")
    c = JobPosting(title="Magazziniere", company="Logistica Finta Srl", comune="Brescia")
    assert not same_job(a, b) and not same_job(a, c)
    assert same_job(a, JobPosting(title="Magazziniere ", company="LOGISTICA FINTA S.R.L."))


def test_simhash_near_duplicate() -> None:
    h = simhash(LONG)
    assert h and near_duplicate(h, simhash(LONG + " "))
    assert not near_duplicate(h, simhash(LONG.replace("magazziniere", "contabile").replace("carrello", "bilancio")
                                         .replace("merci", "fatture").replace("ordini", "registri")))
    assert simhash("troppo corto") == 0 and not near_duplicate(0, 0)
    assert 0 <= h < 2 ** 64


def test_merge_fills_missing_fields() -> None:
    a = JobPosting(title="Magazziniere", company=None, description="breve", salary_min=None)
    b = JobPosting(title="Magazziniere carrellista", company="Alfa", description="molto più lunga", salary_min=1400)
    m = merge(a, b)
    assert m.title == "Magazziniere" and m.company == "Alfa" and m.salary_min == 1400
    assert m.description == "molto più lunga"
    assert merge(JobPosting(), JobPosting()).title is None


def test_same_job_from_three_sources_merged_once(db: Session) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Dedup")
    db.add(profile)
    db.commit()
    linkedin = _raw("email_alert", title="Magazziniere carrellista", company="Logistica Finta Srl",
                    location="Bergamo, Lombardia, Italia", url="https://www.linkedin.com/jobs/view/4012345678/",
                    external_id="linkedin:4012345678")
    page = _raw("jsonld", title="Magazziniere - carrellista", company="Logistica Finta S.r.l.",
                location="Bergamo", url="https://www.logisticafinta.it/lavora-con-noi/magazziniere?utm_source=x",
                description=LONG, salary_min=1400, salary_max=1600, salary_unit="mese")
    adzuna = _raw("adzuna", title="MAGAZZINIERE CARRELLISTA", company="Logistica Finta",
                  location="Bergamo", url="https://www.adzuna.it/land/ad/4400001", external_id="adzuna:4400001",
                  contract="permanent")
    other = _raw("adzuna", title="Saldatore", company="Logistica Finta", location="Bergamo",
                 external_id="adzuna:4400099", url="https://www.adzuna.it/land/ad/4400099")
    new, merged = upsert_jobs(db, profile, [linkedin, page, adzuna, other])
    assert len(new) == 2 and merged == 2
    jobs = list(db.exec(select(Job).where(Job.profile_id == profile.id)).all())
    assert len(jobs) == 2
    job = next(j for j in jobs if "Magazziniere" in (j.data["title"] or ""))
    assert job.data["description"] == LONG and job.data["salary_min"] == 1400 and job.data["contract"] == "permanent"
    assert job.canonical_key == "linkedin:4012345678" and job.fingerprint is not None
    assert job.data["comune"] == "Bergamo" and job.status == "in_analisi"
    # una seconda ricerca con gli stessi annunci non crea né duplica nulla
    again, merged_again = upsert_jobs(db, profile, [adzuna, linkedin, other])
    assert again == [] and merged_again == 3
    assert len(db.exec(select(Job).where(Job.profile_id == profile.id)).all()) == 2


def test_upsert_with_empty_fields(db: Session) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Vuoto")
    db.add(profile)
    db.commit()
    new, merged = upsert_jobs(db, profile, [_raw("manual"), _raw("manual")])
    assert len(new) == 2 and merged == 0


def test_upsert_date_only_posted_at(db: Session) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Date")
    db.add(profile)
    db.commit()
    raws = [_raw("jsonld", title="Magazziniere", company="Alfa", posted_at="2026-11-01"),
            _raw("jsonld", title="Saldatore", company="Beta", posted_at="non è una data"),
            _raw("adzuna", title="Operaio", company="Gamma", posted_at="2026-11-02T08:00:00")]
    new, _ = upsert_jobs(db, profile, raws)
    assert [j.posted_at.tzinfo is not None if j.posted_at else None for j in new] == [True, None, True]


def test_malformed_url_dropped_not_fatal(db: Session) -> None:
    """B11: un link malformato (es. da un avviso email) non interrompe la ricerca: l'URL si scarta."""
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Link rotto")
    db.add(profile)
    db.commit()
    new, _ = upsert_jobs(db, profile, [_raw("email_alert", title="Magazziniere", url="http://[rotto/annuncio"),
                                       _raw("email_alert", title="Carrellista", url="https://finta.it/a/1")])
    assert [j.url for j in new] == [None, "https://finta.it/a/1"]


def test_upsert_keeps_local_data_of_a_known_job(db: Session) -> None:
    """T9: requisiti letti dal PDF del bando e allegati trovati restano dopo la ricerca successiva."""
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name=f"Dedup T9 {uuid.uuid4().hex[:12]}")
    db.add(profile)
    db.commit()
    raw = _raw("inpa", external_id="b1", title="Concorso finto", url="https://inpa.example/bando?id=b1")
    [job], _ = upsert_jobs(db, profile, [raw])
    job.data = {**job.data, "concorso": {"requisiti_pdf": [{"tipo": "titolo", "valore": "diploma"}]},
                "attachments": [{"url": "https://inpa.example/a.pdf"}]}
    db.add(job)
    db.commit()
    _, merged = upsert_jobs(db, profile, [raw])
    db.refresh(job)
    assert merged == 1
    assert job.data["concorso"]["requisiti_pdf"] == [{"tipo": "titolo", "valore": "diploma"}]
    assert job.data["attachments"] == [{"url": "https://inpa.example/a.pdf"}]
