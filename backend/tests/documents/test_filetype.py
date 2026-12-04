"""Tipo di un file dai primi byte (spec JS e formati §5): la tabella nostra confrontata con quella di puremagic."""

import io
import zipfile

import pytest

from searchjob.documents.readers import filetype
from tests.utils.docs import make_docx, make_pdf, make_png

# Firme di puremagic/magic_data.json (MIT, commit 83ddc31) con la posizione, e il tipo che deve dare la nostra tabella
PUREMAGIC = [
    ("25504446", 0, ".pdf"), ("d0cf11e0a1b11ae1", 0, ".ole"), ("7b5c72746631", 0, ".rtf"),
    ("89504e470d0a1a0a", 0, ".png"), ("ffd8ff", 0, ".jpg"), ("474946383761", 0, ".gif"),
    ("474946383961", 0, ".gif"), ("49492a00", 0, ".tif"), ("4d5a9000", 0, "exe"),
    ("6674797068656978", 4, ".heic"), ("6674797068657663", 4, ".heic"),
]


@pytest.mark.parametrize(("hexsig", "offset", "kind"), PUREMAGIC)
def test_signatures_agree_with_puremagic(hexsig: str, offset: int, kind: str) -> None:
    data = b"\0" * offset + bytes.fromhex(hexsig) + b"\0" * 64
    assert filetype.detect(data) == kind


def _zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, body in members.items():
            z.writestr(name, body)
    return buf.getvalue()


def test_real_generated_files() -> None:
    assert filetype.detect(make_pdf(["Annuncio"])) == ".pdf"
    assert filetype.detect(make_png()) == ".png"
    assert filetype.detect(make_docx(["Magazziniere"])) == ".docx"


@pytest.mark.parametrize(("members", "kind"), [
    ({"[Content_Types].xml": b"", "xl/workbook.xml": b""}, ".xlsx"),
    ({"ppt/presentation.xml": b""}, ".pptx"),
    ({"mimetype": b"application/vnd.oasis.opendocument.text", "content.xml": b""}, ".odt"),
    ({"mimetype": b"application/vnd.oasis.opendocument.spreadsheet", "content.xml": b""}, ".ods"),
    ({"mimetype": b"application/epub+zip"}, ".zip"),
    ({"a.txt": b"x"}, ".zip"),
])
def test_zip_families_from_member_names(members: dict[str, bytes], kind: str) -> None:
    assert filetype.detect(_zip(members)) == kind


def test_broken_zip_is_still_a_zip() -> None:
    assert filetype.detect(b"PK\x03\x04" + b"\0" * 40) == ".zip"


@pytest.mark.parametrize("data", [b"RIFF\0\0\0\0WEBPVP8 ", b"\x7fELF\x02\x01\x01"])
def test_webp_and_elf(data: bytes) -> None:
    assert filetype.detect(data) in {".webp", "elf"}
    assert (filetype.detect(data) == "elf") == data.startswith(b"\x7fELF")


@pytest.mark.parametrize("data", [
    b"<html><body>Annuncio</body></html>", b"BMW cerca un meccanico a Brescia: invia il CV", b"", b"MZ",
    b"RIFF\0\0\0\0WAVEfmt ", b'{"jobs": []}',
])
def test_text_and_unknown_have_no_kind(data: bytes) -> None:
    assert filetype.detect(data) is None


def test_pdf_marker_within_the_first_kilobyte() -> None:
    assert filetype.detect(b"\0" * 500 + b"%PDF-1.7\n") == ".pdf"
    assert filetype.detect(b"\0" * 1100 + b"%PDF-1.7\n") is None
    assert filetype.detect(b"<html><p>Scarica il %PDF del bando</p></html>") is None


def test_bmp_needs_its_header() -> None:
    header = b"BM" + (70).to_bytes(4, "little") + b"\0\0\0\0" + (54).to_bytes(4, "little") + b"\0" * 56
    assert filetype.detect(header) == ".bmp"


@pytest.mark.parametrize(("content_type", "kind"), [
    ("application/pdf", ".pdf"), ("application/vnd.ms-excel; charset=x", ".xls"), ("application/msword", ".doc"),
    ("image/jpeg", ".jpg"), ("text/html; charset=utf-8", None), ("", None),
])
def test_content_type_hint(content_type: str, kind: str | None) -> None:
    assert filetype.from_content_type(content_type) == kind
