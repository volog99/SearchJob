"""Documenti d'identità: riconoscimento locale (mai inviati all'AI)."""

import re
import unicodedata

from rapidfuzz import fuzz

_KEYWORDS = [
    (("CARTA DIDENTITA", "IDENTITY CARD", "CARTA DI IDENTITA"), "Carta d'identità"),
    (("PATENTE DI GUIDA", "DRIVING LICENCE"), "Patente"),
    (("PASSAPORTO", "PASSPORT"), "Passaporto"),
    (("PERMESSO DI SOGGIORNO", "RESIDENCE PERMIT"), "Permesso di soggiorno"),
    (("TESSERA SANITARIA", "TESSERA EUROPEA"), "Tessera sanitaria"),
    (("TESSERINO DEL CODICE FISCALE", "TESSERA DEL CODICE FISCALE", "TESSERINO CODICE FISCALE"), "Codice fiscale"),
]
# Segni che ha solo un documento d'identità (un CV parla di nascita e cittadinanza, non di rilascio e statura).
_SIGNS = re.compile(r"RILASCIAT[AO] (?:DA|IL)|ISSUED BY|ISSUING AUTHORITY|DATA DI SCADENZA|DATE OF EXPIRY|STATURA\b"
                    r"|FIRMA DEL TITOLARE|HOLDERS SIGNATURE|COMUNE DI RILASCIO|\b[A-Z]{2}\d{5}[A-Z]{2}\b")
# Per un testo breve basta uno di questi segni (o di `_SIGNS`) accanto alla parola chiave.
_SHORT_SIGNS = re.compile(_SIGNS.pattern + r"|REPUBBLICA ITALIANA|MINISTERO DELL ?INTERNO|MOTORIZZAZIONE|QUESTURA"
                          r"|DATA DI RILASCIO|DATA DI EMISSIONE|DATE OF ISSUE|TITOLARE|AGENZIA DELLE ENTRATE"
                          r"|DATA DI SCADENZA|SERVIZIO SANITARIO")
_CV_HEAD = ("CURRICULUM", "EUROPASS", "RESUME")
HEAD_CHARS, SCAN_CHARS, FUZZY_SCORE, MIN_SIGNS = 400, 6000, 85, 2
_MRZ_LINE = re.compile(r"^[A-Z0-9<]{25,44}$", re.M)


def _plain(text: str) -> str:
    s = unicodedata.normalize("NFD", text.upper())
    return "".join(c for c in s if not unicodedata.combining(c)).replace("'", "").replace("’", "")


def has_mrz(text: str | None) -> bool:
    """La zona a lettura ottica (righe con «<<») del retro della CIE o del passaporto."""
    plain = _plain(text or "").replace(" ", "")
    return any("<<" in line for line in _MRZ_LINE.findall(plain))


def _label(area: str, *, fuzzy: bool) -> str | None:
    for keys, label in _KEYWORDS:
        if any(k in area for k in keys):
            return label
    if fuzzy:  # l'OCR sbaglia una o due lettere («CARTA Dl IDENTlTA»)
        for keys, label in _KEYWORDS:
            if any(len(k) >= 8 and fuzz.partial_ratio(k, area) >= FUZZY_SCORE for k in keys):
                return label
    return None


def detect_identity(text: str | None) -> str | None:
    """Tipo di documento d'identità se il testo lo è chiaramente, altrimenti None.

    Un CV che cita "patente di guida B" non deve essere scambiato per un documento d'identità: la parola chiave
    conta in testa a un testo breve, con una zona MRZ, oppure ovunque se ci sono almeno due segni propri di un
    documento d'identità (rilascio, scadenza, statura, numero) e il testo non comincia come un CV.
    """
    if not text:
        return None
    plain = _plain(text)
    mrz = has_mrz(text)
    if mrz:
        if label := _label(plain, fuzzy=False):
            return label
    elif len(plain) < 2500 and _SHORT_SIGNS.search(plain) and (label := _label(plain[:HEAD_CHARS], fuzzy=True)):
        return label  # testo breve: la parola chiave più un segno che un CV non ha (un CV corto cita la patente)
    elif not any(word in plain[:HEAD_CHARS] for word in _CV_HEAD):
        area = plain[:SCAN_CHARS]
        if len(set(_SIGNS.findall(area))) >= MIN_SIGNS and (label := _label(area, fuzzy=True)):
            return label
    return "Documento d'identità" if mrz else None


def _to_pdf_page(data: bytes) -> bytes:
    import io

    from PIL import Image, ImageOps

    if data[:4] == b"%PDF":
        return data
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    buf = io.BytesIO()
    image.save(buf, format="PDF", resolution=150)
    return buf.getvalue()


def merge_front_back_pdf(front: bytes, back: bytes) -> bytes:
    """Unisce fronte e retro (immagini o PDF) in un unico PDF da allegare."""
    import io

    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for part in (front, back):
        for page in PdfReader(io.BytesIO(_to_pdf_page(part))).pages:
            writer.add_page(page)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def parse_mrz_text(text: str) -> dict | None:
    """Legge una zona MRZ (TD1/TD2/TD3) da testo già estratto. Tutto in locale."""
    from searchjob.documents.mrz import MRZ

    lines = [ln.replace(" ", "") for ln in text.upper().splitlines()]
    lines = [ln for ln in lines if _MRZ_LINE.fullmatch(ln) and "<" in ln]
    for size in (3, 2):
        for i in range(len(lines) - size + 1):
            mrz = MRZ(lines[i:i + size])
            if mrz.mrz_type and mrz.valid_score >= 60:
                d = mrz.to_dict()
                return {"type": d.get("type"), "number": (d.get("number") or "").replace("<", ""),
                        "surname": d.get("surname"), "names": d.get("names"),
                        "expiration_date": _mrz_date(d.get("expiration_date")),
                        "birth_date": _mrz_date(d.get("date_of_birth"), past=True), "valid": mrz.valid}
    return None


def _mrz_date(value: str | None, *, past: bool = False) -> str | None:
    if not value or len(value) != 6 or not value.isdigit():
        return None
    yy, mm, dd = int(value[:2]), value[2:4], value[4:]
    century = 1900 if (past and yy > 30) else 2000
    return f"{century + yy}-{mm}-{dd}"
