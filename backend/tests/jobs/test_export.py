import csv
import io
import uuid
import zipfile

from searchjob.jobs.export import HEADERS, export_jobs
from searchjob.jobs.models import Job, JobContact, JobMatch

PID = uuid.uuid4()


def _job(**data: object) -> Job:
    return Job(profile_id=PID, source="recipe_page", url="https://dittafinta.it/j/1",
               data={"title": "Magazziniere", "company": "Ditta Finta", "location": "Bergamo", **data})


def _rows() -> list:
    plain = _job()
    hostile = _job(title='=HYPERLINK("http://male.it","clic")', company="+cmd|' /C calc'!A0",
                   location="Città – «sede» àèìòù €", salary_min=24000)
    contact = JobContact(job_id=hostile.id, kind="email", value="@sum(1+1)@ditta.it", origin="sito_azienda",
                         source_url="https://dittafinta.it/contatti")
    return [(plain, None, []), (hostile, JobMatch(job_id=hostile.id, profile_id=PID, score=81), [contact])]


def _csv(data: bytes) -> list[list[str]]:
    assert data.startswith(b"\xef\xbb\xbf")  # utf-8-sig per Excel
    return list(csv.reader(io.StringIO(data.decode("utf-8-sig")), delimiter=";"))


def test_csv_without_contacts_and_headers() -> None:
    rows = _csv(export_jobs(_rows(), "csv"))
    assert rows[0] == HEADERS
    first = dict(zip(HEADERS, rows[1], strict=True))
    assert first["Titolo"] == "Magazziniere" and first["Contatti"] == "" and first["Punteggio"] == ""
    assert "linkedin.com/search" in first["Ricerca LinkedIn"]


def test_csv_formula_injection_and_special_chars() -> None:
    second = dict(zip(HEADERS, _csv(export_jobs(_rows(), "csv"))[2], strict=True))
    assert second["Titolo"].startswith("'=HYPERLINK")
    assert second["Azienda"].startswith("'+cmd")
    assert second["Contatti"].startswith("'@sum")
    assert second["Sede"] == "Città – «sede» àèìòù €"
    assert second["Punteggio"] == "81" and second["RAL minima"] == "24000"


def test_xlsx_has_no_formulas() -> None:
    data = export_jobs(_rows(), "xlsx")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        sheet = z.read("xl/worksheets/sheet1.xml").decode()
        strings = z.read("xl/sharedStrings.xml").decode()
    assert "<f>" not in sheet
    assert "=HYPERLINK" in strings and "'=HYPERLINK" not in strings.replace("&apos;", "'")  # testo, senza apice
    assert "Città – «sede» àèìòù €" in strings


def test_export_endpoint(client, superuser_token_headers: dict[str, str], db) -> None:  # noqa: ANN001
    from sqlmodel import select

    from searchjob.core.config import settings
    from searchjob.models import User
    from searchjob.profiles.models import Profile

    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Export {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    kept, gone = Job(profile_id=p.id, data={"title": "Tenuto"}), Job(profile_id=p.id, data={"title": "Scartato"})
    db.add_all([kept, gone])
    db.commit()
    db.add(JobMatch(job_id=gone.id, profile_id=p.id, status="scartato"))
    db.commit()
    url = f"{settings.API_V1_STR}/profiles/{p.id}/jobs/export"
    r = client.get(url, headers=superuser_token_headers, params={"fmt": "csv"})
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    assert "Tenuto" in r.content.decode("utf-8-sig") and "Scartato" not in r.content.decode("utf-8-sig")
    r = client.get(url, headers=superuser_token_headers)
    assert r.status_code == 200 and r.content.startswith(b"PK")


def test_read_with_and_attachments_columns() -> None:
    read, empty = _job(read_with="json"), _job()
    rows = _csv(export_jobs([(read, None, []), (empty, None, [])], "csv",
                            attachments={read.id: ["bando.pdf", "=modulo.docx"]}))
    first, second = (dict(zip(HEADERS, r, strict=True)) for r in rows[1:])
    assert first["Letto con"] == "dati JSON" and first["Allegati"] == "bando.pdf\n'=modulo.docx"
    assert second["Letto con"] == "" and second["Allegati"] == ""  # campi nuovi vuoti: niente errori
    labels = {code: dict(zip(HEADERS, _csv(export_jobs([(_job(read_with=code), None, [])], "csv"))[1],
                             strict=True))["Letto con"] for code in ("pagina", "browser", "documento", "altro")}
    assert labels == {"pagina": "pagina", "browser": "browser", "documento": "documento", "altro": ""}


def test_export_endpoint_lists_saved_attachments(client, normal_user_token_headers: dict[str, str],  # noqa: ANN001
                                                 db) -> None:  # noqa: ANN001
    from searchjob.core.config import settings
    from searchjob.documents.models import Document

    h = normal_user_token_headers
    pid = uuid.UUID(client.post(f"{settings.API_V1_STR}/profiles/", json={"name": f"Export {uuid.uuid4().hex[:12]}"},
                                headers=h).json()["id"])
    job = Job(profile_id=pid, data={"title": "Con allegati", "read_with": "browser"})
    db.add(job)
    db.commit()

    def doc(name: str, **over: object) -> Document:
        return Document(profile_id=pid, sha256=uuid.uuid4().hex, original_name=name, storage_path=name, **over)

    linked, shared, private = doc("bando.pdf", job_id=job.id), doc("modulo.docx"), doc("carta.pdf", category="identita")
    db.add_all([linked, shared, private])
    db.commit()
    job.data = {**job.data, "attachments": [{"url": "https://ente-finto.it/m.docx", "name": "m.docx",
                                             "document_id": str(shared.id)},
                                            {"url": "https://ente-finto.it/c.pdf", "name": "c.pdf",
                                             "document_id": str(private.id)}]}
    db.add(job)
    db.commit()
    r = client.get(f"{settings.API_V1_STR}/profiles/{pid}/jobs/export", headers=h, params={"fmt": "csv"})
    row = dict(zip(HEADERS, _csv(r.content)[1], strict=True))
    assert row["Letto con"] == "browser" and row["Allegati"] == "bando.pdf\nmodulo.docx"
