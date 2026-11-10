"""Email (.eml) e archivi ZIP (spec Fase 11 §A.6): il testo dell'email, e ogni allegato o file diventa un documento.

Limiti per gli ZIP: pochi file, dimensione totale contenuta, nessun rapporto di compressione sospetto (zip bomb),
tutto in memoria (niente file estratti sul disco).
"""

import io
import zipfile
from email import message_from_bytes, policy
from pathlib import PurePosixPath

CONTAINER_EXT = {".eml", ".zip"}
MAX_FILES = 200
MAX_TOTAL = 100 * 1024 * 1024
MAX_RATIO = 100


def _eml(data: bytes) -> tuple[str, list[tuple[str, bytes]]]:
    from searchjob.documents.readers.office import _html

    msg = message_from_bytes(data, policy=policy.default)
    body = msg.get_body(preferencelist=("plain", "html"))  # type: ignore[attr-defined]
    text = ""
    if body is not None:
        content = body.get_content()
        text = _html(content.encode()) if body.get_content_type() == "text/html" else str(content)
    header = "\n".join(f"{k}: {msg[k]}" for k in ("Subject", "Date") if msg[k])
    children = [(part.get_filename(), part.get_payload(decode=True) or b"")
                for part in msg.iter_attachments()  # type: ignore[attr-defined]
                if part.get_filename()][:MAX_FILES]
    return f"{header}\n\n{text}".strip(), children


def _skip(name: str) -> bool:
    parts = PurePosixPath(name).parts
    return name.endswith("/") or any(p.startswith(".") or p == "__MACOSX" for p in parts)


def _zip(data: bytes) -> list[tuple[str, bytes]]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = [info for info in archive.infolist() if not _skip(info.filename)]
        if len(entries) > MAX_FILES:
            raise ValueError(f"Archivio ZIP con troppi file (più di {MAX_FILES}): dividilo in archivi più piccoli")
        if sum(info.file_size for info in entries) > MAX_TOTAL:
            raise ValueError("Archivio ZIP troppo grande (oltre 100 MB una volta aperto)")
        for info in entries:
            if info.file_size / max(info.compress_size, 1) > MAX_RATIO:
                raise ValueError("Archivio ZIP sospetto: un file è compresso in modo anomalo e non viene aperto")
        return [(PurePosixPath(info.filename).name, archive.read(info)) for info in entries]


def read_container(data: bytes, ext: str) -> tuple[str, list[tuple[str, bytes]]]:
    if ext == ".eml":
        return _eml(data)
    return "", _zip(data)
