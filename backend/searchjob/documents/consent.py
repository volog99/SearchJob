"""Documenti d'identità o nel dubbio e conferme dell'utente (spec Provider AI liberi §5.1, §5.3).

Il riconoscimento avviene sul PC, prima di qualunque invio all'AI. «Nel dubbio è identità»: un documento che l'OCR
legge troppo male per escluderlo non va al cloud senza conferma. La domanda («identita», a quale provider) si salva
nello stato del documento (`da_confermare`), così la rotta risponde senza rifare l'OCR.
"""

import re
from typing import Literal

from searchjob.documents import CONSENT_PENDING, CONSENT_PHASE, IDENTITY_LABEL
from searchjob.documents.classify import classify
from searchjob.documents.identity import detect_identity, has_mrz
from searchjob.documents.models import JOB_FILE, Document
from searchjob.documents.readers import IMAGE_EXT
from searchjob.documents.vision import needs_help

PENDING, PHASE = CONSENT_PENDING, CONSENT_PHASE
Kind = Literal["identita", "dubbio"]

_ASKS = {
    "identita": "Può essere un documento d'identità: per leggerlo con {provider} serve la tua conferma",
    # nel dubbio: la finestra chiede anche «È un documento d'identità?» (§5.3); il testo distingue i due casi
    "dubbio": "Si legge male e può essere un documento d'identità: per leggerlo con {provider} serve la tua conferma",
    "immagine": "Per mandare l'immagine intera a {provider} serve la tua conferma",
}
_PARSE = {kind: re.compile("^" + re.escape(text).replace(re.escape("{provider}"), "(?P<provider>.+)") + "$")
          for kind, text in _ASKS.items()}
_NOT_READ = (None, "testo")  # testo già nel file (o nulla): la confidenza dell'OCR non dice niente
NEEDS_IMAGE = "Il testo non si legge: per leggerlo serve l'immagine"


def identity_type(doc: Document) -> str | None:
    """Il tipo d'identità riconosciuto sul PC, o None: testo (parole, MRZ), tipi d'identità di `tipi.yaml`,
    categoria scelta dall'utente (vale sempre, anche con un testo chiarissimo). Un «No» dell'utente per un documento
    nel dubbio vale per parole chiave e tipi, non per la MRZ né per la categoria «identita»."""
    if said_no(doc) and doc.category != "identita" and not has_mrz(doc.text):
        return None
    if label := detect_identity(doc.text):
        return label
    if (found := classify(doc.text)) and found.category == "identita":
        return found.doc_type
    return (doc.doc_type or IDENTITY_LABEL) if doc.category == "identita" else None


def said_no(doc: Document) -> bool:
    """L'utente ha risposto «No» a «È un documento d'identità?» per questo documento (vale solo per lui)."""
    return bool(doc.identity_user_says_no)


def _scannable(name: str) -> bool:
    """Foto o PDF (una scansione senza testo): può essere la copia di un documento d'identità."""
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return ext in IMAGE_EXT or ext == ".pdf"


def in_doubt(doc: Document) -> bool:
    """Testo letto dall'OCR (o rifatto dall'AI su un OCR incerto) sotto la soglia e nessun tipo riconosciuto, o
    categoria vuota con testo vuoto. L'allegato di un annuncio non parla dell'utente: mai nel dubbio."""
    if doc.category == JOB_FILE or said_no(doc):
        return False
    if not doc.category and not (doc.text or "").strip():
        return _scannable(doc.original_name)  # un .docx o un .txt vuoto non nasconde un documento d'identità
    return doc.read_method not in _NOT_READ and needs_help(doc.ocr_confidence) and classify(doc.text) is None


def needs_image(doc: Document) -> bool:
    """Foto o scansione da cui l'OCR non ha letto nulla: «solo il testo» manderebbe un testo vuoto. Dai valori salvati
    dell'OCR (il testo di un documento d'identità è già tolto); stessa regola di `noOcrText` nel frontend."""
    method = doc.read_method or ""
    return _scannable(doc.original_name) and not doc.ocr_confidence and not method.startswith("testo")


def sensitivity(doc: Document) -> tuple[Kind, str | None] | None:
    """(«identita», tipo) o («dubbio», None) per i documenti che al cloud vanno solo con conferma; None per gli altri."""
    if label := identity_type(doc):
        return "identita", label
    return ("dubbio", None) if in_doubt(doc) else None


def ask(doc: Document, kind: str, provider: str) -> None:
    """Il documento si ferma qui finché l'utente non conferma con un clic («Leggi con l'AI»). Da chiamare prima di
    togliere il testo: un documento riconosciuto d'identità non è «nel dubbio»."""
    if kind == "identita" and identity_type(doc) is None:
        kind = "dubbio"
    doc.status, doc.status_message = PENDING, _ASKS[kind].format(provider=provider)
    doc.phase, doc.progress = PHASE, 100


def pending(doc: Document) -> tuple[str, str] | None:
    """(cosa chiedere, a chi) dallo stato salvato, o None se il documento non aspetta una conferma."""
    if doc.status != PENDING:
        return None
    for kind, pattern in _PARSE.items():
        if m := pattern.match(doc.status_message or ""):
            return ("identita" if kind == "dubbio" else kind), m.group("provider")
    return "identita", "AI"  # messaggio rovinato: si chiede comunque la conferma più prudente


def asks_identity(doc: Document) -> bool:
    """Il documento aspetta la conferma perché nel dubbio: la finestra chiede anche «È un documento d'identità?».
    Dallo stato salvato (il testo di un documento d'identità è già tolto e sembrerebbe nel dubbio)."""
    return doc.status == PENDING and bool(_PARSE["dubbio"].match(doc.status_message or ""))
