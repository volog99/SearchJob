"""Generazione CV: HTML da template → PDF (Playwright/Chromium) e DOCX (python-docx)."""

import hashlib
import io
import re
import uuid
from dataclasses import asdict
from html import unescape
from pathlib import Path
from typing import Any, Literal

from jinja2 import Environment, FileSystemLoader, select_autoescape
from pypdf import PdfReader
from sqlmodel import Session, func, select

from searchjob.core import clock
from searchjob.core.files import save_file
from searchjob.cv.ats_pdf import check_pdf
from searchjob.cv.docx import render_docx as _render_docx
from searchjob.cv.models import GeneratedCV
from searchjob.cv.privacy_clause import clause_text
from searchjob.cv.quality import quality
from searchjob.cv.settings import CvSettings, photo_uri
from searchjob.cv.settings import load as load_settings
from searchjob.cv.text import render_txt
from searchjob.documents.models import Document
from searchjob.documents.naming import archive_name
from searchjob.profiles import Sheet, split_name
from searchjob.profiles.contacts import Contacts, effective_contacts
from searchjob.profiles.dates import parse_it_date

Style = Literal["ats", "moderno", "europass", "stampa"]  # «stampa»: due colonne, solo per la carta (non per i filtri)
STYLE_LABEL = {"ats": "ATS", "moderno": "Moderno", "europass": "Europass", "stampa": "Stampa"}
_ENV = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"),
                   autoescape=select_autoescape(["html", "j2"]), trim_blocks=True, lstrip_blocks=True)
TITLES = {
    "it": {"summary": "Profilo", "competencies": "Competenze", "experience": "Esperienza professionale",
           "education": "Istruzione e formazione", "certifications": "Patenti, attestati e certificazioni",
           "languages": "Lingue", "personal_skills": "Competenze personali", "phone": "Telefono",
           "address": "Residenza", "now": "oggi", "projects": "Progetti", "volunteer": "Volontariato",
           "publications": "Pubblicazioni", "interests": "Interessi", "references": "Referenze",
           "custom": "Altro"},
    "en": {"summary": "Profile", "competencies": "Skills", "experience": "Work experience",
           "education": "Education and training", "certifications": "Licences and certifications",
           "languages": "Languages", "personal_skills": "Personal skills", "phone": "Phone",
           "address": "Location", "now": "present", "projects": "Projects", "volunteer": "Volunteering",
           "publications": "Publications", "interests": "Interests", "references": "References",
           "custom": "Other"},
}


_CTX_KEY = {"summary": "summary", "skills": "competencies", "work": "work", "education": "education",
            "certs": "certs", "languages": "languages"}


def _fmt(raw: str | None) -> str:
    d = parse_it_date(raw)
    if d is None or d.year is None:
        return ""
    return f"{d.month:02d}/{d.year}" if d.month else str(d.year)


def _period(start: str | None, end: str | None, now: str) -> str:
    a, b = _fmt(start), _fmt(end) if end else now
    return f"{a} - {b}" if a else (b if end else "")  # trattino semplice: i filtri lo leggono sempre


def _cert(title: str, org: str | None, date: str | None) -> dict[str, str]:
    return {"title": title, "org": org or "", "year": _fmt(date)}


def _certs(sheet: Sheet) -> list[dict[str, str]]:
    return ([{**_cert(f"Patente {', '.join(p.categorie)}{' + CQC' if p.cqc else ''}", None, None),
              "year": _fmt(p.scadenza) and f"scad. {_fmt(p.scadenza)}"} for p in sheet.patenti if p.categorie]
            + [_cert(a.nome, a.ente, a.data) for a in sheet.attestati if a.nome]
            + [_cert(c.name, c.issuer, c.date) for c in sheet.certificates if c.name])


def build_context(sheet: Sheet, contacts: Contacts, lang: str = "it", privacy: bool = False,
                  settings: CvSettings | None = None, photo: str | None = None) -> dict[str, Any]:
    """`settings`: ordine, sezioni nascoste e competenze in evidenza dello studio; `photo`: data URI o None."""
    settings = settings or CvSettings()
    t = TITLES[lang]
    order = [x for x in settings.order if x not in settings.hidden]
    extra_map = {key: {"key": key, "title": t[key], "rows": [i.model_dump() for i in items]}
                 for key, items in settings.extra.items() if items and key in order}
    ctx: dict[str, Any] = {
        "lang": lang, "t": t, "basics": sheet.basics, "contacts": contacts, "photo": photo, "order": order,
        "privacy": clause_text(lang) if privacy else None,
        "summary": sheet.basics.summary,
        "work": [{**w.model_dump(), "period": _period(w.startDate, w.endDate, t["now"])} for w in sheet.work],
        "education": [{**e.model_dump(), "period": _period(e.startDate, e.endDate, t["now"]) if e.startDate else _fmt(e.endDate)} for e in sheet.education],
        "competencies": settings.highlight or [s.name for s in sheet.skills if s.name],
        "certs": _certs(sheet),
        "languages": [f"{lg.language} ({lg.fluency})" if lg.fluency else lg.language
                      for lg in sheet.languages if lg.language],
        "extra_map": extra_map, "extras": [extra_map[k] for k in order if k in extra_map],
        "compact": settings.pages == 1,
    }
    # una sezione nascosta sparisce da tutti i modelli e dal DOCX
    ctx.update({_CTX_KEY[s]: None if s == "summary" else [] for s in settings.hidden if s in _CTX_KEY})
    return ctx


def render_html(sheet: Sheet, contacts: Contacts, style: Style, lang: str = "it", privacy: bool = False,
                settings: CvSettings | None = None, photo: str | None = None) -> str:
    ctx = build_context(sheet, contacts, lang, privacy, settings, photo)
    return _ENV.get_template(f"{style}.html.j2").render(**ctx)


def render_text(sheet: Sheet, contacts: Contacts, lang: str = "it", privacy: bool = False,
                settings: CvSettings | None = None) -> str:
    return render_txt(build_context(sheet, contacts, lang, privacy, settings))


def render_letter_html(sheet: Sheet, contacts: Contacts, paragraphs: list[str], company: str | None,
                       lang: str = "it") -> str:
    return _ENV.get_template("lettera.html.j2").render(
        basics=sheet.basics, contacts=contacts, paragraphs=paragraphs, company=company, lang=lang,
        date=clock.today_rome().strftime("%d/%m/%Y"))


def html_to_pdf(html: str) -> bytes:
    from playwright.sync_api import sync_playwright

    from searchjob.core.browser import in_use_scope, launch_chromium, new_page

    with sync_playwright() as p, in_use_scope():
        browser = launch_chromium(p)
        try:
            page = new_page(browser)
            page.set_content(html, wait_until="load")
            pdf: bytes = page.pdf(format="A4", print_background=True, prefer_css_page_size=True)
            return pdf
        finally:
            browser.close()


# Adattato da ai-job-search/tools/verify_pdf.py: un PDF senza testo estraibile è illeggibile per gli ATS
def pdf_has_text(pdf: bytes, min_chars: int = 40) -> bool:
    text = "".join((page.extract_text() or "") for page in PdfReader(io.BytesIO(pdf)).pages)
    return len(text.strip()) >= min_chars


def render_docx(sheet: Sheet, contacts: Contacts, style: Style, lang: str = "it", privacy: bool = False,
                settings: CvSettings | None = None) -> bytes:
    return _render_docx(build_context(sheet, contacts, lang, privacy, settings), style)


def _store(session: Session, profile_id: uuid.UUID, data: bytes, name: str, mime: str) -> Document:
    doc_id = uuid.uuid4()
    ext = name.rsplit(".", 1)[-1]
    path = save_file(f"{profile_id}/{doc_id}.{ext}", data, encrypted=True)
    doc = Document(id=doc_id, profile_id=profile_id, sha256=hashlib.sha256(data + doc_id.bytes).hexdigest(),  # ogni versione è un documento distinto
                   original_name=name, archive_name=name, storage_path=path, mime=mime,
                   category="cv_generati", doc_type="CV", status="analizzato")
    session.add(doc)
    return doc


def generate_cv(session: Session, profile: Any, style: Style, lang: str = "it", *,
                sheet: Sheet | None = None, job_id: uuid.UUID | None = None,
                report: dict[str, Any] | None = None, privacy: bool = False,
                purpose: str | None = None) -> GeneratedCV:
    sheet = sheet or Sheet.model_validate(profile.sheet or {})
    contacts = effective_contacts(profile)
    version = 1 + (session.exec(select(func.max(GeneratedCV.version)).where(
        GeneratedCV.profile_id == profile.id, GeneratedCV.style == style)).one() or 0)
    surname = split_name(sheet.basics.name)[1]
    detail = f"v{version}" + ("-adattato" if job_id else "")
    cv_settings = load_settings(profile)
    html = render_html(sheet, contacts, style, lang, privacy, cv_settings, photo_uri(session, cv_settings, style))
    pdf = html_to_pdf(html)
    checked = quality(sheet, unescape(re.sub(r"<[^>]+>", " ", html)))  # testo finale, con i contatti veri
    report = {**(report or {}), "qualita": {"score": checked.score,
                                            "suggestions": [asdict(x) for x in checked.suggestions]}}
    pdf_name = archive_name("cv_generati", STYLE_LABEL[style], surname, detail, None, "pdf")
    report["ats_pdf"] = check_pdf(pdf, sheet.model_copy(update={"basics": sheet.basics.model_copy(
        update={"email": contacts.email, "phone": contacts.phone})}), pdf_name).model_dump()
    docx = render_docx(sheet, contacts, style, lang, privacy, cv_settings)
    pdf_doc = _store(session, profile.id, pdf, pdf_name, "application/pdf")
    docx_doc = _store(session, profile.id, docx, archive_name("cv_generati", STYLE_LABEL[style], surname, detail, None, "docx"),
                      "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    from searchjob.cv.refresh import prune, sheet_hash

    purpose = purpose or ("annuncio" if job_id else "generale")
    record = GeneratedCV(profile_id=profile.id, style=style, lang=lang, version=version, job_id=job_id, purpose=purpose,
                         report=report, sheet_hash=sheet_hash(Sheet.model_validate(profile.sheet or {})),
                         pdf_document_id=pdf_doc.id, docx_document_id=docx_doc.id)
    session.add(record)
    session.commit()
    if purpose == "generale":
        prune(session, profile.id, style)
    session.refresh(record)
    return record
