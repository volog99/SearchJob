"""Caricamento documenti: deduplica, salvataggio cifrato, estrazione del testo in background."""

import hashlib
import mimetypes
import re
import uuid
from typing import Any

from sqlmodel import Session, col, select

from searchjob import monitor
from searchjob.ai.runner import ConsentRequired
from searchjob.core import tasks
from searchjob.core.errors import friendly
from searchjob.core.files import read_file, save_file
from searchjob.core.vault import VaultLocked
from searchjob.documents import consent, vision
from searchjob.documents.models import JOB_FILE, Document
from searchjob.documents.ocr import OcrUnavailable
from searchjob.documents.readers import IMAGE_EXT, Extraction, ScannedWithoutOcr, read
from searchjob.documents.readers import pdf as readers_pdf
from searchjob.documents.readers.containers import read_container
from searchjob.monitor import DocumentEvent
from searchjob.privacy import Consent, Data, take_consents

PHASE_AFTER_EXTRACT = {"testo_estratto": ("analisi AI", 60), "da_verificare": ("da verificare", 100)}
MAX_VISION_PAGES = 50  # pagine scansionate rilette dall'AI per documento
ANALYST = "analista_documenti"
MANUAL_MESSAGE = "Testo non leggibile automaticamente: installa Tesseract o inserisci i dati a mano"
VAULT_WAIT = "in attesa della cassaforte"
VAULT_MESSAGE = "La cassaforte è chiusa. Sblocca la cassaforte e riprova: il documento riparte da solo"


def _wait_for_vault(session: Session, doc: Document) -> dict:
    """Niente errore: il documento resta in attesa e `resume_after_unlock` lo rimette in coda."""
    doc.status, doc.status_message = "caricato", VAULT_MESSAGE
    doc.phase, doc.progress = VAULT_WAIT, 0
    session.add(doc)
    session.commit()
    return {"waiting": "cassaforte"}


def resume_after_unlock(session: Session) -> int:
    """Alla riapertura della cassaforte riparte la lettura dei documenti rimasti in attesa (anche quelli finiti in
    errore per la cassaforte chiusa prima di questa correzione). Restituisce quanti ne ha rimessi in coda."""
    waiting = session.exec(select(Document).where(
        (Document.phase == VAULT_WAIT)
        | ((Document.status == "errore") & col(Document.status_message).contains("VaultLocked")))).all()
    for doc in waiting:
        doc.status, doc.status_message, doc.phase, doc.progress = "caricato", None, "caricato", 5
        session.add(doc)
    session.commit()
    for doc in waiting:
        tasks.submit("document.extract", {"document_id": str(doc.id)})
    return len(waiting)


def ingest_upload(session: Session, profile: Any, filename: str, data: bytes,
                  batch: uuid.UUID | None = None, *, category: str | None = None,
                  job_id: uuid.UUID | None = None, purpose: str | None = None) -> Document:
    """`batch`: il caricamento di cui fa parte (finestra «Dati trovati»); un file già in archivio resta del suo.
    `job_id` e `category`: allegato salvato dal dettaglio di un annuncio (categoria `annuncio`, mai analizzato per il
    profilo); un file già in archivio prende solo il legame con l'annuncio, se non ne ha già uno e non ha una
    categoria sua (un documento d'identità non diventa mai allegato di un annuncio). `purpose`: caricato per una
    lettura dedicata («contratto»): si legge il testo, ma il Lettore di documenti non lo analizza per la scheda."""
    digest = hashlib.sha256(data).hexdigest()
    existing = session.exec(select(Document).where(Document.profile_id == profile.id,
                                                   Document.sha256 == digest)).first()
    if existing:
        if job_id and existing.job_id is None and existing.category in (None, JOB_FILE):
            existing.job_id = job_id
            session.add(existing)
            session.commit()
            session.refresh(existing)
        return existing
    doc_id = uuid.uuid4()
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    ext = ext if re.fullmatch(r"[a-z0-9]{1,8}", ext) else "bin"
    path = save_file(f"{profile.id}/{doc_id}.{ext}", data, encrypted=True)
    doc = Document(id=doc_id, profile_id=profile.id, sha256=digest, original_name=filename,
                   storage_path=path, mime=mimetypes.guess_type(filename)[0], upload_batch=batch,
                   category=category, job_id=job_id, purpose=purpose)
    session.add(doc)
    session.commit()
    session.refresh(doc)
    tasks.submit("document.extract", {"document_id": str(doc.id)})
    return doc


MAX_DEPTH = 2  # ZIP dentro ZIP: al massimo due livelli


def ingest_many(session: Session, profile: Any, filename: str, data: bytes, depth: int = 0,
                batch: uuid.UUID | None = None) -> list[Document]:
    """Un file caricato → i suoi documenti: lo ZIP diventa un documento per file, l'EML resta e porta i suoi allegati."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ("zip", "eml"):
        return [ingest_upload(session, profile, filename, data, batch)]
    if depth >= MAX_DEPTH:
        raise ValueError(f"{filename}: archivi uno dentro l'altro troppo profondi")
    _, children = read_container(data, f".{ext}")
    docs = [ingest_upload(session, profile, filename, data, batch)] if ext == "eml" else []
    for name, content in children:
        docs += ingest_many(session, profile, name, content, depth + 1, batch)
    return docs


def _engine() -> Any:
    from searchjob.core.db import engine

    return engine


def run_extract(payload: dict) -> dict:
    """Lettura del testo. Con un `actor_id` nel payload il lavoro consuma qui, alla prima lettura, la conferma data
    con un clic (gettone monouso in memoria, mai nel payload): un riavvio o «Riprova» non la ritrovano."""
    with Session(_engine()) as session:
        doc = session.get(Document, uuid.UUID(payload["document_id"]))
        if doc is None:
            return {"skipped": True}
        actor = payload.get("actor_id")
        consents = take_consents(uuid.UUID(actor), doc.id) if actor else ()
        doc.phase, doc.progress = "lettura del testo", 25
        doc.analyzed_on = None  # si rilegge: il «dove» dell'analisi di prima non vale più
        session.add(doc)
        session.commit()
        tasks.report(25, f"Leggo il testo di {doc.original_name} (anche con l'OCR se è una scansione)")
        try:
            data = read_file(doc.storage_path)
        except VaultLocked:  # dopo un riavvio: il file è cifrato e la cassaforte non è ancora aperta
            return _wait_for_vault(session, doc)
        result: Extraction | None = None
        try:
            result = read(data, doc.original_name)
            doc.text, doc.ocr_confidence, doc.read_method = result.text, result.confidence, result.method
            doc.status, doc.status_message = "testo_estratto", None
        except ScannedWithoutOcr as exc:  # PDF solo scansionato senza Tesseract: resta l'AI
            result = exc.extraction
            doc.text, doc.ocr_confidence, doc.read_method = result.text, result.confidence, result.method
            doc.status, doc.status_message = "da_verificare", MANUAL_MESSAGE
        except OcrUnavailable:
            doc.text, doc.ocr_confidence, doc.read_method = None, None, None
            doc.status, doc.status_message = "da_verificare", MANUAL_MESSAGE
        except VaultLocked:  # cassaforte chiusa a metà lettura (es. un allegato cifrato)
            return _wait_for_vault(session, doc)
        except ValueError as exc:
            doc.status, doc.status_message = "errore", str(exc)
        except Exception as exc:  # PDF protetti o rovinati, DOCX corrotti, formati immagine non letti
            doc.status, doc.status_message = "errore", (
                f"File non leggibile ({friendly(exc)}). Se è protetto da password o rovinato, "
                "caricane una copia senza protezione oppure inserisci i dati a mano")
        # riconoscimento sul PC prima di ogni invio: identità o dubbio = immagine d'identità per la politica
        sensitive = consent.sensitivity(doc)
        if sensitive and sensitive[0] == "identita":  # monitor: solo il tipo, da elenco chiuso
            monitor.emit(DocumentEvent, document_type=sensitive[1] or "Documento d'identità")
        image_kind = Data.IDENTITY_IMAGE if sensitive else Data.PERSONAL_IMAGE
        try:
            if _is_image(doc.original_name) and doc.status != "errore" and vision.needs_help(doc.ocr_confidence):
                _read_photo(session, doc, data, image_kind, consents)
            elif result is not None and result.scanned and (vision.available(session, doc.profile_id, image_kind)
                                                            or consents or doc.cloud_image_ok):
                _read_pages(session, doc, data, result, image_kind, consents)
        except ConsentRequired as exc:  # solo il cloud potrebbe leggerla: si aspetta il clic dell'utente
            return _stop_for_consent(session, doc, exc.ask, exc.provider)
        doc.phase, doc.progress = PHASE_AFTER_EXTRACT.get(doc.status, ("errore", 100))
        job_file = doc.category == JOB_FILE  # il bando non parla dell'utente: niente proposte per il profilo
        if job_file and doc.status == "testo_estratto":
            doc.phase, doc.progress = "fatto", 100
        unread = _is_image(doc.original_name) or bool(result and result.scanned)
        if doc.status == "testo_estratto" and not job_file and unread and not (doc.text or "").strip():
            doc.status, doc.phase = "da_verificare", "da verificare"  # un testo vuoto non va a nessuna analisi
            doc.status_message, doc.progress = consent.NEEDS_IMAGE, 100
        # caricato per una lettura dedicata: niente Analista, tranne per l'identità, che passa da lì per essere
        # archiviata (testo tolto, nessuna AI senza conferma)
        dedicated = bool(doc.purpose) and consent.identity_type(doc) is None
        if dedicated and doc.status == "testo_estratto":
            doc.phase, doc.progress = "fatto", 100
        analyze = doc.status == "testo_estratto" and not job_file and not dedicated
        confirmed = any(c.kind == "identita" for c in consents)
        if not confirmed and not job_file and (provider := _waits_for_consent(session, doc, result)):
            return _stop_for_consent(session, doc, "identita", provider)  # nel dubbio: niente invio automatico
        session.add(doc)
        session.commit()
        if analyze and confirmed:  # con la conferma l'analisi parte in questo stesso giro (il gettone non si salva)
            from searchjob.profiles import analyze_confirmed

            return analyze_confirmed(str(doc.id), consents)
        if analyze and tasks.is_registered("document.analyze"):
            tasks.submit("document.analyze", {"document_id": str(doc.id)})
        return {"status": doc.status}


def _stop_for_consent(session: Session, doc: Document, kind: str, provider: str) -> dict[str, str]:
    identity = consent.identity_type(doc)
    consent.ask(doc, kind, provider)  # prima di togliere il testo: «nel dubbio» o «d'identità» dipende da lui
    if identity:  # d'identità: l'OCR (MRZ compresa) non resta in chiaro mentre si aspetta;
        doc.text = None  # dopo il clic il lavoro rilegge il file
    session.add(doc)
    session.commit()
    return {"status": doc.status}


def _waits_for_consent(session: Session, doc: Document, result: Extraction | None) -> str | None:
    """Il provider a cui chiedere la conferma se il passo dopo andrebbe solo al cloud: l'Analista per un testo nel
    dubbio, il Lettore di foto per una foto o una scansione d'identità o nel dubbio rimaste senza testo."""
    kind = consent.sensitivity(doc)
    # una lettura dedicata (`purpose`, es. «Leggi il contratto») chiede la sua conferma quando parte
    if doc.status == "testo_estratto" and kind and kind[0] == "dubbio" and not doc.purpose:
        return cloud_only(session, doc.profile_id, ANALYST)
    unread = _is_image(doc.original_name) or bool(result and result.scanned)
    if doc.status == "da_verificare" and kind and unread:
        return cloud_only(session, doc.profile_id, vision.ROLE)
    return None


def cloud_only(session: Session, profile_id: uuid.UUID, role: str) -> str | None:
    """Il nome del primo provider del ruolo se la sua catena non ha modelli sul PC: il dato andrebbe solo al
    cloud. None con un modello sul PC o senza provider (nessun invio possibile)."""
    from searchjob.ai import runner

    if runner.first_local_model(session, role, profile_id):
        return None
    first = runner.first_model(session, role, profile_id)
    return first.provider if first else None


def _is_image(filename: str) -> bool:
    return "." in filename and "." + filename.rsplit(".", 1)[-1].lower() in IMAGE_EXT


def _read_photo(session: Session, doc: Document, data: bytes, kind: Data, consents: tuple[Consent, ...]) -> None:
    """OCR incerto o assente: la legge il Lettore di foto con il provider scelto, dove la politica lo permette."""
    doc.phase, doc.progress = "lettura con l'AI", 40
    session.add(doc)
    session.commit()  # prima del report (regola 148)
    tasks.report(40, f"La foto {doc.original_name} si legge male: la legge l'AI")
    reading = vision.read_document(session, doc, data, doc.text or "", data=kind, consents=consents)
    if reading:
        doc.text, doc.read_method = reading.text, reading.method
        doc.status, doc.status_message = "testo_estratto", None


EXPOSURE = ("ai_locale", "ai_testo", "ai_immagine")  # l'etichetta dice la lettura che ha mandato più fuori dal PC


def _read_pages(session: Session, doc: Document, data: bytes, result: Extraction, kind: Data,
                consents: tuple[Consent, ...]) -> None:
    """Pagine scansionate di un PDF rilette dal Lettore di foto (lavori rimandati R1)."""
    pages, targets = list(result.pages), result.scanned[:MAX_VISION_PAGES]
    methods: set[str] = set()
    for n, index in enumerate(targets, 1):
        doc.phase, doc.progress = "lettura con l'AI", 30 + round(25 * n / len(targets))
        session.add(doc)
        session.commit()  # prima del report (regola 148)
        tasks.report(doc.progress, f"{doc.original_name}: pagina {n} di {len(targets)} con l'AI")
        try:
            image = readers_pdf.render_page(data, index)
        except Exception:  # noqa: BLE001 - una pagina che non si disegna resta all'OCR
            continue
        reading = vision.read_document(session, doc, image, pages[index] if index < len(pages) else "", data=kind,
                                       consents=consents)
        if reading and index < len(pages):
            pages[index] = reading.text
            methods.add(reading.method)
    if not methods:
        return
    method = max(methods, key=EXPOSURE.index)
    doc.text = "\n\n".join(p for p in pages if p).strip()
    doc.read_method = method if len(result.scanned) == len(pages) else f"testo+{method}"
    doc.status, doc.status_message = "testo_estratto", None
    if len(result.scanned) > MAX_VISION_PAGES:
        doc.status_message = (f"Lette con l'AI le prime {MAX_VISION_PAGES} pagine scansionate: "
                              "le altre con l'OCR")


tasks.register("document.extract", run_extract, lane="interactive")
