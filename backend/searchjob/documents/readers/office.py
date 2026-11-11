# Lettura DOCX senza dipendenze adattata da AIHawk/src/aihawk/profile.py (read_resume)
"""Documenti di testo (spec Fase 11 §A.6): DOCX, ODT, RTF, DOC (con LibreOffice), HTML, TXT, MD."""

import html
import io
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

OFFICE_EXT = {".docx", ".odt", ".rtf", ".doc", ".txt", ".md", ".html", ".htm"}
DOC_TIMEOUT = 60


def _xml_paragraphs(xml: str, paragraph_end: str) -> str:
    xml = re.sub(paragraph_end, "\n", xml)
    lines = (html.unescape(re.sub(r"<[^>]+>", "", line)).strip() for line in xml.split("\n"))
    return "\n".join(line for line in lines if line)


MAX_XML = 50 * 1024 * 1024  # il testo di un documento vero pesa pochi MB: oltre è un archivio costruito per riempire la memoria


def _member(z: zipfile.ZipFile, name: str) -> str:
    if z.getinfo(name).file_size > MAX_XML:
        raise ValueError("Documento troppo grande da leggere: il testo al suo interno supera i 50 MB")
    return z.read(name).decode("utf-8", errors="ignore")


def _docx(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = _member(z, "word/document.xml")
    return _xml_paragraphs(xml, r"</w:p>")


def _odt(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = _member(z, "content.xml")
    return _xml_paragraphs(xml, r"</text:(?:p|h)>")


def _rtf(data: bytes) -> str:
    from striprtf.striprtf import rtf_to_text

    return rtf_to_text(data.decode("latin-1", errors="ignore")).strip()


def _html(data: bytes) -> str:
    from parsel import Selector

    page = Selector(text=data.decode("utf-8", errors="ignore"))
    texts = page.xpath("//body//text()[not(ancestor::script) and not(ancestor::style)]").getall()
    return "\n".join(t.strip() for t in texts if t.strip())


def _doc(data: bytes) -> str:
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice is None:
        raise ValueError("Il formato .doc (Word vecchio) si legge solo con LibreOffice installato: salvalo come "
                         "DOCX o PDF e ricaricalo")
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "documento.doc"
        source.write_bytes(data)
        subprocess.run([soffice, "--headless", "--convert-to", "docx", "--outdir", tmp, str(source)],
                       check=True, capture_output=True, timeout=DOC_TIMEOUT)
        return _docx((Path(tmp) / "documento.docx").read_bytes())


def read_office(data: bytes, ext: str) -> str:
    if ext == ".docx":
        return _docx(data)
    if ext == ".odt":
        return _odt(data)
    if ext == ".rtf":
        return _rtf(data)
    if ext == ".doc":
        return _doc(data)
    if ext in {".html", ".htm"}:
        return _html(data)
    return data.decode("utf-8", errors="ignore")
