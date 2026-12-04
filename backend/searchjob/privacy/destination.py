"""Dove può andare un dato verso l'AI (spec provider AI liberi §4): l'unica fonte della regola.

Funzione pura: niente database, niente ora. Il runner la chiede per ogni modello della catena; le conferme arrivano
già filtrate per documento (il runner scarta quelle di un altro documento).
"""

import re
import uuid
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

Ask = Literal["identita", "immagine"]


class Data(StrEnum):
    """Che cosa si manda."""

    PUBLIC_TEXT = "public_text"  # annunci, pagine dei siti, testo delle locandine
    PERSONAL_TEXT = "personal_text"  # profilo, CV, risposte, documenti dell'utente (Salute compresa)
    IDENTITY_TEXT = "identity_text"  # testo di un documento d'identità
    PUBLIC_IMAGE = "public_image"  # locandine, pagine scansionate degli annunci
    PERSONAL_IMAGE = "personal_image"  # foto o scansione di un documento dell'utente
    IDENTITY_IMAGE = "identity_image"  # foto o scansione di un documento d'identità
    OBLIGATIONS = "obligations"  # obblighi NASpI/ADI: mai all'AI


IMAGES = frozenset({Data.PUBLIC_IMAGE, Data.PERSONAL_IMAGE, Data.IDENTITY_IMAGE})
IDENTITY = frozenset({Data.IDENTITY_TEXT, Data.IDENTITY_IMAGE})


class Verdict(StrEnum):
    SEND = "send"
    SEND_TEXT_ONLY = "send_text_only"  # parte il testo (OCR pseudonimizzato), l'immagine resta sul PC
    ASK = "ask"  # serve una conferma dell'utente
    NEVER = "never"


@dataclass(frozen=True)
class Consent:
    """Data dall'utente con un clic, mai salvata per l'identità."""

    kind: Ask
    document_id: uuid.UUID


@dataclass(frozen=True)
class Route:
    verdict: Verdict
    pseudonymize: bool  # sempre True verso il cloud
    ask: Ask | None = None  # cosa chiedere se verdict == ASK


def route(data: Data, *, local: bool, consents: frozenset[str] = frozenset(),
          remembered_image: bool = False) -> Route:
    """Tabella §4.2. `consents`: i tipi di conferma («identita», «immagine») di questo documento;
    `remembered_image`: «Immagine, sempre per questo documento» (mai per l'identità)."""
    if data is Data.OBLIGATIONS:
        return Route(Verdict.NEVER, not local)
    if local:
        return Route(Verdict.SEND, False)
    if data in IDENTITY and "identita" not in consents:
        return Route(Verdict.ASK, True, "identita")
    if data is Data.PERSONAL_IMAGE and not ("immagine" in consents or remembered_image):
        return Route(Verdict.SEND_TEXT_ONLY, True)
    if data is Data.IDENTITY_IMAGE and "immagine" not in consents:  # il ricordo non vale per l'identità
        return Route(Verdict.SEND_TEXT_ONLY, True)
    return Route(Verdict.SEND, True)


_MRZ_LINE = re.compile(r"[A-Z0-9<]{25,44}")  # stessa forma di `documents.identity` (righe con «<»)


def strip_mrz(text: str) -> str:
    """Toglie le righe MRZ (zona a lettura ottica) di un documento d'identità, anche con gli spazi dell'OCR."""
    lines = text.splitlines()
    kept = [ln for ln in lines if not ("<" in ln and _MRZ_LINE.fullmatch(ln.replace(" ", "").upper()))]
    return "\n".join(kept) if len(kept) != len(lines) else text
