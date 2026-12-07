"""Contesto comune degli strumenti MCP: sessione, profilo, maschera dei dati personali e registro delle azioni.

Tutto ciò che esce verso il client MCP (Claude Desktop è un'AI cloud) passa da `privacy.pseudonymize()`: i
segnaposto restano stabili per tutta la vita del processo; le bozze in chiaro restano solo dentro SearchJob."""

import uuid
from collections.abc import Callable, Collection
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from fastapi import HTTPException
from sqlmodel import Session, col, select

from searchjob.ai.runner import known_values
from searchjob.applications.models import ApplicationEvent
from searchjob.core import audit
from searchjob.core.db import engine
from searchjob.models import User
from searchjob.privacy import PiiMap, drop_excluded, pseudonymize
from searchjob.profiles.models import Profile

WHO = "Claude Desktop (MCP)"  # chi ha agito, nel registro di audit e in quello della candidatura
_PII = PiiMap()  # solo in memoria: il client vede i segnaposto, mai i valori
_PHONE_HOSTS = {"wa.me", "api.whatsapp.com"}  # il numero nel link è un telefono: si maschera (errore 522)


class McpError(Exception):
    """Errore spiegato all'utente in italiano (mascherato come ogni altra uscita)."""


def open_session() -> Session:
    return Session(engine)


def parse_id(value: str, what: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(value).strip())
    except ValueError:
        raise McpError(f"Id {what} non valido: usa quello restituito dagli strumenti di ricerca") from None


def pick_profile(profiles: list[Profile], wanted: str | None) -> Profile:
    """Il profilo indicato; senza indicazione l'unico che c'è (con più profili si chiede quale)."""
    if wanted:
        wanted_id = parse_id(wanted, "del profilo")
        found = next((p for p in profiles if p.id == wanted_id), None)
        if found is None:
            raise McpError("Profilo non trovato: vedi lo strumento «profili»")
        return found
    if not profiles:
        raise McpError("Nessun profilo: crealo prima in SearchJob")
    if len(profiles) > 1:
        raise McpError("Ci sono più profili: indica `profilo` con l'id dato dallo strumento «profili»")
    return profiles[0]


def profile_for(session: Session, wanted: str | None) -> Profile:
    return pick_profile(list(session.exec(select(Profile).order_by(col(Profile.created_at))).all()), wanted)


def owner_of(session: Session, profile: Profile) -> User:
    """L'utente proprietario: le funzioni delle rotte controllano la proprietà come per l'interfaccia."""
    user = session.get(User, profile.owner_id)
    if user is None:
        raise McpError("Profilo senza utente: aprilo in SearchJob")
    return user


def public_url(value: Any) -> bool:
    """Indirizzo web pubblico (http/https), non un link che porta un telefono come quelli di WhatsApp."""
    if not isinstance(value, str):
        return False
    url = urlsplit(value)
    return url.scheme in ("http", "https") and (url.hostname or "") not in _PHONE_HOSTS


def _mask_link(link: str, mask: Callable[[str], str]) -> str:
    """Schema, host e percorso intatti (`/jobs/view/3912345678/`); query e frammento passano dalla maschera, la
    password dell'indirizzo non esce mai."""
    url = urlsplit(link)
    userinfo, at, host = url.netloc.rpartition("@")
    if at:
        user, colon, _password = userinfo.partition(":")
        host = f"{mask(user)}{':***' if colon else ''}@{host}"
    return urlunsplit((url.scheme, host, url.path, mask(url.query), mask(url.fragment)))


def masked(session: Session, profile_id: uuid.UUID | None, value: Any, public: Collection[str] = ()) -> Any:
    """Maschera ricorsiva di testi, dizionari e liste con i valori noti del profilo e i riconoscitori generici.

    Senza profilo (elenco dei profili, errori prima di sapere quale) valgono i valori noti di tutti i profili.
    `public`: chiavi del dizionario principale con un URL pubblico (il link dell'annuncio): host e percorso
    restano intatti, il resto passa dalla maschera. Prima della maschera si tolgono le chiavi di
    `CLOUD_EXCLUDED_BASICS` (nascita, cittadinanza, albi, indirizzo…), come in `run_role`: il client è un'AI cloud."""
    value = drop_excluded(value)
    ids =[profile_id] if profile_id else list(session.exec(select(Profile.id)).all())
    knowns = [known_values(session, pid) for pid in ids] or [{}]

    def text(v: str) -> str:
        for known in knowns:  # un giro per profilo: le chiavi dei valori noti si ripetono tra profili
            v = pseudonymize(v, _PII, known)
        return v

    def walk(v: Any) -> Any:
        if isinstance(v, str):
            return text(v)
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        if isinstance(v, list | tuple):
            return [walk(x) for x in v]
        return v

    if isinstance(value, dict) and public:
        return {k: _mask_link(x, text) if k in public and public_url(x) else walk(x) for k, x in value.items()}
    return walk(value)


def mask_with(text: str, known: dict[str, str]) -> str:
    """Maschera con valori noti in più (il nome di un contatto), con gli stessi segnaposto stabili del processo."""
    return pseudonymize(text, _PII, known)


def http_error(exc: HTTPException) -> McpError:
    return McpError(str(exc.detail))


def record(session: Session, profile_id: uuid.UUID, what: str, *, application_id: uuid.UUID | None = None,
           detail: str | None = None, to: str | None = None) -> None:
    """Registro delle azioni fatte via MCP: audit sempre, e nella candidatura (Candidature → registro) se c'è."""
    audit.record(session, WHO, what, to, [], {"profile_id": str(profile_id),
                                              **({"application_id": str(application_id)} if application_id else {})})
    if application_id:
        session.add(ApplicationEvent(application_id=application_id, kind="mcp", detail=detail or what))
    session.commit()
