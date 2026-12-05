"""Allegati degli annunci (spec JS e formati §6): prima di salvarli si controlla il contenuto, perché l'estensione
non basta. File finti costruiti qui: nessun documento reale."""

import io
import time
import zipfile
import zlib
from typing import Any

import pytest
from pypdf.generic import DictionaryObject, NameObject, TextStringObject

from searchjob.documents import filecheck
from searchjob.documents.filecheck import UnsafeFile, check
from tests.utils.docs import make_docx, make_pdf, make_png

ODT_MIME = b"application/vnd.oasis.opendocument.text"
CT_WORD = (b'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"')
CT_MACRO = b'ContentType="application/vnd.ms-word.document.macro&#69;nabled.main+xml"'  # &#69; = E


def _zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in members.items():
            z.writestr(name, body)
    return buf.getvalue()


def _members(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {n: z.read(n) for n in z.namelist()}


def _docx_with(changes: dict[str, bytes]) -> bytes:
    """DOCX vero (python-docx) riscritto con membri cambiati o aggiunti (mai sostituzioni sui byte compressi)."""
    return _zip({**_members(make_docx(["Bando di prova"])), **changes})


def _odt(extra: dict[str, bytes] | None = None) -> bytes:
    return _zip({"mimetype": ODT_MIME, "content.xml": b"<office:document-content/>", **(extra or {})})


def test_allowed_files_pass() -> None:
    assert check(make_pdf(["Bando per magazziniere"]), "bando.pdf") == ".pdf"
    assert check(make_docx(["Mansioni"]), "Avviso.DOCX") == ".docx"
    assert check(_odt(), "avviso.odt") == ".odt"
    assert check(b"{\\rtf1\\ansi Ciao}", "nota.rtf") == ".rtf"
    assert check(make_png(), "locandina.png") == ".png"
    assert check(b"\xff\xd8\xff\xe0" + b"\0" * 40, "foto.jpeg") == ".jpg"


@pytest.mark.parametrize("name", ["setup.exe", "archivio.zip", "posta.eml", "script.js", "pagina.html", "senza"])
def test_types_outside_the_list_are_refused(name: str) -> None:
    with pytest.raises(UnsafeFile, match="non ammesso"):
        check(make_pdf(["x"]), name)


def test_signature_must_match_the_extension() -> None:
    with pytest.raises(UnsafeFile, match="non corrisponde"):
        check(make_pdf(["x"]), "bando.docx")
    with pytest.raises(UnsafeFile, match="non corrisponde"):
        check(b"MZ" + b"\0" * 100, "bando.pdf")  # un programma travestito da PDF
    with pytest.raises(UnsafeFile, match="non corrisponde"):
        check(b"testo semplice", "nota.rtf")


def test_too_big() -> None:
    with pytest.raises(UnsafeFile, match="10 MB"):
        check(b"%PDF-1.4\n" + b"0" * filecheck.MAX_BYTES, "grande.pdf")


@pytest.mark.parametrize("member", ["word/embeddings/Microsoft_Excel_Worksheet.xlsx", "word/embeddings/oleObject1.bin",
                                    "word/activeX/activeX1.xml", "xl/activeX/activeX1.bin"])
def test_embedded_objects_and_activex_are_refused(member: str) -> None:
    with pytest.raises(UnsafeFile, match="oggetti incorporati"):
        check(_docx_with({member: b"<x/>"}), "bando.docx")


def test_office_with_macros_is_refused() -> None:
    with pytest.raises(UnsafeFile, match="macro"):
        check(_docx_with({"word/vbaProject.bin": b"\0" * 10}), "bando.docx")
    ctypes = _members(make_docx(["x"]))["[Content_Types].xml"]
    renamed = ctypes.replace(CT_WORD, CT_MACRO)  # .docm rinominato, tipo scritto con un riferimento a carattere
    assert renamed != ctypes
    with pytest.raises(UnsafeFile, match="macro"):
        check(_docx_with({"[Content_Types].xml": renamed}), "bando.docx")


def test_remote_template_is_refused_but_a_plain_hyperlink_is_not() -> None:
    name = "word/_rels/document.xml.rels"
    rels = _members(make_docx(["x"]))[name]
    template = (b'<Relationship Id="rId99" TargetMode="External" Target="http://esempio.invalid/t.dotm" '
                b'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/attachedTemplate"/>')
    link = template.replace(b"attachedTemplate", b"hyperlink")
    with pytest.raises(UnsafeFile, match="internet"):
        check(_docx_with({name: rels.replace(b"</Relationships>", template + b"</Relationships>")}), "a.docx")
    assert check(_docx_with({name: rels.replace(b"</Relationships>", link + b"</Relationships>")}), "a.docx") == ".docx"


@pytest.mark.parametrize("xml", [b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><Types>&a;</Types>',
                                 b'<!DOCTYPE Types SYSTEM "http://esempio.invalid/t.dtd"><Types/>'])
def test_xml_with_dtd_or_entities_is_refused(xml: bytes) -> None:
    with pytest.raises(UnsafeFile, match="controllare"):
        check(_docx_with({"[Content_Types].xml": xml}), "a.docx")


def test_odf_with_macros_is_refused() -> None:
    with pytest.raises(UnsafeFile, match="macro"):
        check(_odt({"Basic/Standard/Module1.xml": b"<x/>"}), "avviso.odt")
    with pytest.raises(UnsafeFile, match="macro"):
        check(_odt({"Scripts/python/a.py": b"print"}), "avviso.odt")


def test_zip_bomb_is_refused_before_opening(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(UnsafeFile, match="troppo grande"):  # 2 MB di zeri: compressi più di 100 volte
        check(_docx_with({"word/media/vuoto.png": b"\0" * 2 * 1024 * 1024}), "a.docx")
    monkeypatch.setattr(filecheck, "MAX_UNZIPPED", 1000)
    with pytest.raises(UnsafeFile, match="troppo grande"):
        check(make_docx(["x"]), "a.docx")


def test_rtf_with_objects_is_refused() -> None:
    with pytest.raises(UnsafeFile, match="oggetti"):
        check(b"{\\rtf1 {\\object\\objemb {\\*\\objdata 0105000002000000}}}", "nota.rtf")
    with pytest.raises(UnsafeFile, match="oggetti"):
        check(b"{\\rtf1 {\\*\\OBJDATA 01}}", "nota.rtf")


def test_word_97_with_macros_is_refused() -> None:
    ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 200
    assert check(ole, "vecchio.doc") == ".ole"
    with pytest.raises(UnsafeFile, match="macro"):
        check(ole + "Macros".encode("utf-16-le") + b"\0" * 20, "vecchio.doc")


def _pdf(objects: list[bytes]) -> bytes:
    """PDF con la tabella xref giusta: oggetto 1 il catalogo, 2 le pagine."""
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for i, obj in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % i + obj + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    out.write(b"".join(b"%010d 00000 n \n" % off for off in offsets))
    out.write(b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objects) + 1, xref))
    return out.getvalue()


def _pdf_with(catalog_extra: str, *more: bytes) -> bytes:
    return _pdf([b"<< /Type /Catalog /Pages 2 0 R " + catalog_extra.encode() + b" >>",
                 b"<< /Type /Pages /Kids [] /Count 0 >>", b"<< /S /GoTo /D [2 0 R /Fit] >>", *more])


def test_plain_pdf_passes() -> None:
    assert check(_pdf_with("/PageMode /UseNone"), "bando.pdf") == ".pdf"


@pytest.mark.parametrize("extra", ["/Names << /J#61vaScript 3 0 R >>", "/AA << /O << /S /Launch /F (calc.exe) >> >>",
                                   "/Names << /EmbeddedFiles << /Names [(a) << /Type /EmbeddedFile >>] >> >>",
                                   "/AcroForm << /XFA 3 0 R >>", "/x << /S /Launch /F (calc.exe) >>",
                                   "/x << /S /JavaScript /JS (app.alert) >>", "/x << /RichMedia 3 0 R >>"])
def test_pdf_with_active_content_is_refused(extra: str) -> None:
    with pytest.raises(UnsafeFile, match="azioni automatiche"):
        check(_pdf_with(extra), "bando.pdf")


GOTO = "<< /S /GoTo /D [2 0 R /Fit] >>"
URI = "<< /S /URI /URI (http://esempio.invalid) >>"


@pytest.mark.parametrize("extra", ["/OpenAction 3 0 R", "/AA << /O 3 0 R >>", "/OpenAction [3 0 R /Fit]",
                                   "/OpenAction [0 /XYZ 0 0 0]", "/OpenAction << /S /GoTo /D [3 0 R /Fit] >>",
                                   "/OpenAction (capitolo1)", "/OpenAction /capitolo1",
                                   f"/OpenAction << /S /GoTo /D (a) /Next [3 0 R {GOTO}] >>",
                                   "/AA << /O 3 0 R /C << /S /GoTo /D /fine /Next 3 0 R >> >>",
                                   f"/x << /Type /Page /AA << /PO {GOTO} >> >>"])
def test_pdf_opening_on_a_page_or_view_is_allowed(extra: str) -> None:
    """Una destinazione o un'azione /GoTo cambia solo la pagina o la vista: i bandi la usano spesso."""
    assert check(_pdf_with(extra), "bando.pdf") == ".pdf"


def test_pdf_action_chain_with_a_cycle_is_checked_once() -> None:
    loop = b"<< /S /GoTo /D [2 0 R /Fit] /Next 4 0 R >>"
    assert check(_pdf_with("/OpenAction 4 0 R", loop), "bando.pdf") == ".pdf"


@pytest.mark.parametrize(("extra", "more", "action"), [
    (f"/OpenAction {URI}", [], "URI"),
    ("/OpenAction << /S /U#52I /URI (http://esempio.invalid) >>", [], "URI"),
    ("/AA << /WC << /S /SubmitForm /F (http://esempio.invalid) >> >>", [], "SubmitForm"),
    (f"/OpenAction << /S /GoTo /D [2 0 R /Fit] /Next {URI} >>", [], "URI"),
    ("/OpenAction << /S /GoTo /D (a) /Next [3 0 R << /S /GoToR /F (a.pdf) >>] >>", [], "GoToR"),
    ("/OpenAction 4 0 R", [b"<< /S /GoTo /D [2 0 R /Fit] /Next 5 0 R >>", b"<< /S /ImportData /F (x.fdf) >>"],
     "ImportData"),
    ("/OpenAction << /S /Named /N /Print >>", [], "Named"),
    ("/OpenAction << /S /Rendition /OP 0 >>", [], "Rendition"),
    ("/OpenAction << /S /Inventata >>", [], "Inventata"),
    (f"/x << /Type /Page /AA << /PO {URI} >> >>", [], "URI"),
    ("/AA 4 0 R", [b"<< /O << /S /GoToE /T << /R /C /N (a) >> >> >>"], "GoToE"),
])
def test_pdf_with_a_dangerous_automatic_action_is_refused(extra: str, more: list[bytes], action: str) -> None:
    """Solo /GoTo è ammesso, anche lungo la catena /Next; il messaggio dice quale azione si è trovata."""
    with pytest.raises(UnsafeFile, match="azione automatica pericolosa") as err:
        check(_pdf_with(extra, *more), "bando.pdf")
    assert f"({action}" in str(err.value)


def _chain(length: int) -> list[bytes]:
    return [b"<< /S /GoTo /D [2 0 R /Fit] /Next %d 0 R >>" % (n + 1) for n in range(4, 4 + length)] + [GOTO.encode()]


@pytest.mark.parametrize(("extra", "more"), [
    ("/OpenAction 99 0 R", []), ("/AA << /O 99 0 R >>", []), ("/AA 99 0 R", []), ("/OpenAction 42", []),
    ("/OpenAction << /D [3 0 R /Fit] >>", []), ("/OpenAction << /S 3 0 R >>", []), ("/OpenAction [/Fit]", []),
    ("/OpenAction null", []), ("/AA [3 0 R]", []), ("/OpenAction << /S /GoTo /Next 42 >>", []),
    ("/OpenAction 4 0 R", _chain(40)),
])
def test_pdf_automatic_action_that_cannot_be_checked_is_refused(extra: str, more: list[bytes]) -> None:
    """Nel dubbio si rifiuta: riferimento che non c'è, azione senza tipo, valore strano, catena troppo lunga."""
    with pytest.raises(UnsafeFile, match="azione automatica che non si riesce a controllare"):
        check(_pdf_with(extra, *more), "bando.pdf")


def test_pdf_automatic_action_outside_the_xref_table_is_checked_too() -> None:
    """Un oggetto fuori dalla tabella (un lettore che la ricostruisce lo trova) si controlla come gli altri; se non si
    riesce a leggere, o la chiave sta fuori da ogni oggetto, nel dubbio no."""
    plain = _pdf_with("/PageMode /UseNone")
    orphan = b"\n9 0 obj\n<< /Type /Catalog /OpenAction %s >>\nendobj\n"
    assert check(plain + orphan % GOTO.encode(), "bando.pdf") == ".pdf"
    with pytest.raises(UnsafeFile, match=r"pericolosa \(URI"):
        check(plain + orphan % URI.encode(), "bando.pdf")
    after_dict = b"\n9 0 obj\n<< /Type /Catalog >> /OpenAction " + URI.encode() + b"\nendobj\n"
    after_endobj = orphan % b"[2 0 R /Fit]" + b"/OpenAction " + URI.encode() + b"\n"
    for broken in (orphan % b"[2 0 R /Fit] /Rotta )", b"\ntrailer << /OpenAction [2 0 R /Fit] >>\n", after_dict,
                   after_endobj):
        with pytest.raises(UnsafeFile, match="azione automatica che non si riesce a controllare"):
            check(plain + broken, "bando.pdf")


def _pdf_versions(objects: list[tuple[int, bytes]]) -> bytes:
    """PDF con più definizioni dello stesso oggetto (come un aggiornamento incrementale): la tabella xref punta
    all'ultima."""
    out, offsets = io.BytesIO(), {}
    out.write(b"%PDF-1.4\n")
    for num, obj in objects:
        offsets[num] = out.tell()
        out.write(b"%d 0 obj\n" % num + obj + b"\nendobj\n")
    xref, size = out.tell(), max(offsets) + 1
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % size)
    out.write(b"".join(b"%010d 00000 n \n" % offsets[n] if n in offsets else b"0000000000 65535 f \n"
                       for n in range(1, size)))
    out.write(b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (size, xref))
    return out.getvalue()


def _catalog(extra: str) -> bytes:
    return b"<< /Type /Catalog /Pages 2 0 R " + extra.encode() + b" >>"


PAGES = (2, b"<< /Type /Pages /Kids [] /Count 0 >>")


@pytest.mark.parametrize(("objects", "safe"), [
    ([(1, _catalog(f"/OpenAction {URI}")), PAGES, (1, _catalog(f"/OpenAction {GOTO}"))], False),
    ([(1, _catalog(f"/OpenAction {GOTO}")), PAGES, (1, _catalog(f"/OpenAction {URI}"))], False),
    ([(1, _catalog(f"/AA << /O {URI} >>")), PAGES, (1, _catalog("/PageMode /UseNone"))], False),
    ([(1, _catalog(f"/OpenAction {GOTO}")), PAGES, (1, _catalog("/OpenAction [2 0 R /Fit]"))], True),
    ([(1, _catalog("/OpenAction 5 0 R")), PAGES, (5, GOTO.encode()), (5, URI.encode())], False),
    ([(1, _catalog("/OpenAction 5 0 R")), PAGES, (5, URI.encode()), (5, GOTO.encode())], False),
    ([(1, _catalog("/OpenAction 5 0 R")), PAGES, (5, GOTO.encode()), (5, b"<< /S /GoTo /D /fine >>")], True),
])
def test_every_version_of_an_object_with_an_automatic_action_is_checked(objects: list[tuple[int, bytes]],
                                                                       safe: bool) -> None:
    """Aggiornamenti incrementali (anche dei PDF firmati) ridefiniscono il catalogo o un'azione: passa solo se tutte le
    versioni sono innocue."""
    data = _pdf_versions(objects)
    if safe:
        assert check(data, "bando.pdf") == ".pdf"
    else:
        with pytest.raises(UnsafeFile, match="pericolosa"):
            check(data, "bando.pdf")


@pytest.mark.parametrize(("extra", "more"), [
    ("/OpenAction << /S /GoTo /D [2 0 R /Fit] /S /URI /URI (http://esempio.invalid) >>", []),
    ("/OpenAction << /S /URI /URI (http://esempio.invalid) /S /GoTo /D [2 0 R /Fit] >>", []),
    (f"/OpenAction [2 0 R /Fit] /OpenAction {URI}", []),
    (f"/AA << /O {GOTO} /O {URI} >>", []),
    (f"/OpenAction << /S /GoTo /D [2 0 R /Fit] /Next {GOTO} /Next {URI} >>", []),
    ("/OpenAction 4 0 R", [b"<< /S /GoTo /D [2 0 R /Fit] /S /URI /URI (http://esempio.invalid) >>"]),
])
def test_pdf_action_with_a_duplicated_key_is_refused(extra: str, more: list[bytes]) -> None:
    """pypdf tiene il primo valore di una chiave ripetuta, un altro lettore potrebbe tenere l'ultimo: nel dubbio no."""
    with pytest.raises(UnsafeFile, match="azione automatica"):
        check(_pdf_with(extra, *more), "bando.pdf")


def test_pdf_references_with_another_generation_are_other_objects() -> None:
    """`4 0 R` e `4 1 R` sono oggetti diversi: controllato il primo, il secondo si controlla lo stesso."""
    data = _pdf_with("/OpenAction << /S /GoTo /D (a) /Next [4 0 R 4 1 R] >>", GOTO.encode())
    data = data.replace(b"%%EOF", b"%%EOF\n4 1 obj\n" + URI.encode() + b"\nendobj\n")
    with pytest.raises(UnsafeFile, match=r"pericolosa \(URI"):
        check(data, "bando.pdf")


def test_pdf_names_inside_compressed_data_are_not_keywords() -> None:
    """Byte casuali di un flusso compresso possono formare «/JS»: il controllo guarda la struttura, non i flussi."""
    blob = b"\x00\x01/JS\x00/AA\x00\x9c"
    stream = b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(blob) + blob + b"\nendstream"
    assert check(_pdf_with("/PageMode /UseNone", stream), "bando.pdf") == ".pdf"


@pytest.mark.parametrize("name", [b"/JavaScript", b"/J#61vaScript"])
def test_object_text_hidden_inside_a_stream_is_still_read(name: bytes) -> None:
    """Un oggetto scritto dentro un flusso (un lettore che ricostruisce la tabella lo trova) si controlla lo stesso,
    con i nomi esadecimali tradotti come fa pdfid."""
    inner = b"7 0 obj << /S " + name + b" >> endobj"
    stream = b"<< /Length %d >>\nstream\n" % len(inner) + inner + b"\nendstream"
    with pytest.raises(UnsafeFile, match="azioni automatiche"):
        check(_pdf_with("/PageMode /UseNone", stream), "bando.pdf")


def _objstm_pdf(hidden: bytes, catalog: bytes = b"/Names 4 0 R") -> bytes:
    """PDF 1.5 con `hidden` (oggetto 4) dentro un flusso di oggetti compresso e la tabella xref in un flusso."""
    prefix = b"4 0 "
    packed = zlib.compress(prefix + hidden)
    out = io.BytesIO()
    out.write(b"%PDF-1.5\n")
    offsets = {}
    for num, obj in ((1, b"<< /Type /Catalog /Pages 2 0 R " + catalog + b" >>"),
                     (2, b"<< /Type /Pages /Kids [] /Count 0 >>"),
                     (3, b"<< /Type /ObjStm /N 1 /First %d /Filter /FlateDecode /Length %d >>\nstream\n"
                         % (len(prefix), len(packed)) + packed + b"\nendstream")):
        offsets[num] = out.tell()
        out.write(b"%d 0 obj\n" % num + obj + b"\nendobj\n")
    xref_at = out.tell()
    rows = [b"\x00" + (0).to_bytes(4, "big") + b"\xff\xff"]
    rows += [b"\x01" + offsets[n].to_bytes(4, "big") + b"\x00\x00" for n in (1, 2, 3)]
    rows += [b"\x02" + (3).to_bytes(4, "big") + b"\x00\x00", b"\x01" + xref_at.to_bytes(4, "big") + b"\x00\x00"]
    table = b"".join(rows)
    out.write(b"5 0 obj\n<< /Type /XRef /Size 6 /W [1 4 2] /Root 1 0 R /Length %d >>\nstream\n" % len(table)
              + table + b"\nendstream\nendobj\n")
    out.write(b"startxref\n%d\n%%%%EOF" % xref_at)
    return out.getvalue()


def test_pdf_javascript_hidden_in_an_object_stream_is_refused() -> None:
    assert check(_objstm_pdf(b"<< /Dests 2 0 R >>"), "bando.pdf") == ".pdf"
    with pytest.raises(UnsafeFile, match="azioni automatiche"):
        check(_objstm_pdf(b"<< /JavaScript << /S /JavaScript /JS (app.alert) >> >>"), "bando.pdf")


@pytest.mark.parametrize(("hidden", "catalog"), [
    (b"<< /S /GoTo /D [2 0 R /Fit] >>", b"/OpenAction 4 0 R"),
    (b"<< /Type /Annot /AA << /O << /S /GoTo /D [2 0 R /Fit] >> >> >>", b"/Names 4 0 R"),
])
def test_pdf_automatic_action_inside_an_object_stream_is_refused(hidden: bytes, catalog: bytes) -> None:
    """Un'azione automatica (o il dizionario che la contiene) dentro un /ObjStm: nel dubbio si rifiuta."""
    with pytest.raises(UnsafeFile, match="azione automatica che non si riesce a controllare"):
        check(_objstm_pdf(hidden, catalog), "bando.pdf")


def test_plain_decoy_of_an_object_in_an_object_stream_does_not_count() -> None:
    """La versione compressa (URI) è quella che legge un lettore; una copia innocua scritta in chiaro non la copre."""
    decoy = b"\n4 0 obj\n<< /S /GoTo /D [2 0 R /Fit] >>\nendobj\n"
    with pytest.raises(UnsafeFile, match="azione automatica che non si riesce a controllare"):
        check(_objstm_pdf(b"<< /S /URI /URI (http://esempio.invalid) >>", b"/OpenAction 4 0 R") + decoy, "bando.pdf")


def test_many_automatic_action_names_in_a_long_object_are_checked_quickly() -> None:
    """Un oggetto ostile lungo con molte occorrenze di /AA: la fine di ogni definizione si calcola una volta sola."""
    hostile = b"\n9 0 obj\n<< /Type /Catalog " + b"/AA /x " * 200_000 + b">>\nendobj\n"
    started = time.perf_counter()
    with pytest.raises(UnsafeFile, match="azione automatica"):
        check(_pdf_with("/PageMode /UseNone") + hostile, "bando.pdf")
    assert time.perf_counter() - started < 5


def test_encrypted_pdf_with_an_empty_password_opening_on_a_page_is_allowed() -> None:
    """PDF cifrato con la password vuota (si apre senza chiederla): le azioni si controllano lo stesso."""
    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject

    def encrypted(open_action: Any) -> bytes:
        writer = PdfWriter()
        page = writer.add_blank_page(100, 100)
        writer._root_object[NameObject("/OpenAction")] = open_action(page.indirect_reference)
        writer.encrypt(user_password="", owner_password="proprietario", algorithm="AES-128")
        buf = io.BytesIO()
        writer.write(buf)
        return buf.getvalue()

    assert check(encrypted(lambda page: ArrayObject([page, NameObject("/Fit")])), "bando.pdf") == ".pdf"
    uri = DictionaryObject({NameObject("/S"): NameObject("/URI"), NameObject("/URI"): TextStringObject("http://x")})
    with pytest.raises(UnsafeFile, match=r"pericolosa \(URI"):
        check(encrypted(lambda _: uri), "bando.pdf")


@pytest.mark.parametrize("length", [b"3", b"5 0 R"])
def test_automatic_action_in_a_stream_dictionary_is_checked(length: bytes) -> None:
    """/AA nel dizionario di un flusso, con la lunghezza scritta lì o in un altro oggetto."""
    def page_stream(action: bytes) -> bytes:
        return b"<< /Length " + length + b" /AA << /O " + action + b" >> >>\nstream\nabc\nendstream"

    assert check(_pdf_with("/PageMode /UseNone", page_stream(b"3 0 R"), b"3"), "bando.pdf") == ".pdf"
    with pytest.raises(UnsafeFile, match=r"pericolosa \(URI"):
        check(_pdf_with("/PageMode /UseNone", page_stream(URI.encode()), b"3"), "bando.pdf")


def test_unreadable_pdf_structure_is_refused() -> None:
    with pytest.raises(UnsafeFile, match="rovinato"):
        check(b"%PDF-1.5\n1 0 obj << /Type /ObjStm >> stream\nxx", "rotto.pdf")
