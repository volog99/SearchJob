"""«Verifica» e «Salva» di una voce della libreria dei connettori (spec Selezione rapida §5.3).

Verifica non salva nulla. Salva mette i segreti solo nella cassaforte, aggiunge i connettori MCP spenti e chiede
la conferma esplicita (con registro di audit) per le voci contrarie ai termini d'uso."""

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field, TypeAdapter, ValidationError
from sqlmodel import Session, select

from searchjob.catalog.connectors import ConnectorSpec, fill, get_connector
from searchjob.core.errors import friendly
from searchjob.core.vault import VaultLocked, vault

PROBE_QUERY = "offerte di lavoro"
ADMIN_ONLY = "Solo l'amministratore può salvare una chiave che vale per tutti gli utenti"
_EMAIL = TypeAdapter(EmailStr)


class SetupError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status, self.message = status, message


class ConnectorSetupCheck(BaseModel):
    ok: bool
    message: str
    tools: list[str] = Field(default_factory=list)


class ConnectorSetupSaved(BaseModel):
    kind: str  # email | chiave | connettore | fonte | nessuno
    id: str | None = None
    message: str


def spec_for(item_id: str, *, admin: bool) -> ConnectorSpec:
    try:
        spec = get_connector(item_id)
    except KeyError:
        raise SetupError(404, "Connettore non in libreria") from None
    if spec.tipo == "personalizzato":
        raise SetupError(400, "Per un connettore personalizzato scrivi indirizzo o comando a mano")
    if spec.tipo == "mcp_locale" and not admin:
        raise SetupError(403, "Solo l'amministratore può collegare un connettore locale (comando)")
    return spec


def _check_url(label: str, url: str, *, admin: bool) -> None:
    """https pubblico; http o https su questa macchina (localhost) solo per l'amministratore."""
    from searchjob.connectors import service

    if service.is_local(url) and not admin:
        raise SetupError(403, f"«{label}»: solo l'amministratore può usare un indirizzo su questa macchina")
    try:
        service.check_url(url)
    except ValueError:
        raise SetupError(422, f"«{label}» deve essere un indirizzo https pubblico") from None


def _values(spec: ConnectorSpec, raw: dict[str, str], *, admin: bool) -> dict[str, str]:
    """Valori dei soli campi richiesti dalla voce; un campo non facoltativo vuoto è un errore."""
    values = {f.id: str(raw.get(f.id) or "").strip() for f in spec.campi}
    for f in spec.campi:
        value = values[f.id]
        if not f.facoltativo and not value:
            raise SetupError(422, f"Compila «{f.etichetta}»")
        if not value:
            continue
        if f.tipo == "numero" and not value.isdigit():
            raise SetupError(422, f"«{f.etichetta}» deve essere un numero")
        if f.tipo == "email":
            try:
                _EMAIL.validate_python(value)
            except ValidationError:
                raise SetupError(422, f"«{f.etichetta}» non è un indirizzo email valido") from None
        if f.tipo == "url":
            _check_url(f.etichetta, value, admin=admin)
    return values


def _global_secrets(spec: ConnectorSpec, values: dict[str, str]) -> list[Any]:
    """Campi segreti compilati che finiscono in una chiave della cassaforte comune a tutti gli utenti."""
    return [f for f in spec.campi if f.tipo == "segreto" and f.cassaforte and values[f.id]]


def _require_admin(spec: ConnectorSpec, values: dict[str, str], user: Any) -> None:
    if (spec.tipo == "ricerca_web" or _global_secrets(spec, values)) and not user.is_superuser:
        raise SetupError(403, ADMIN_ONLY)


def _secret(spec: ConnectorSpec, values: dict[str, str]) -> str | None:
    return next((values[f.id] for f in spec.campi if f.tipo == "segreto" and values[f.id]), None)


def _short(exc: BaseException) -> str:
    return friendly(exc, ours=True)[:200]


# --- email: lo stesso elenco di Candidature › Email candidature ---

def _mail_data(spec: ConnectorSpec, values: dict[str, str]) -> dict[str, Any]:
    smtp, imap = spec.smtp or {}, spec.imap or {}
    host = values.get("smtp_host") or smtp.get("host")
    if not host:
        raise SetupError(422, "Compila «Server di invio (SMTP)»")
    port = int(values.get("smtp_porta") or smtp.get("porta") or 587)
    security = smtp.get("sicurezza") or ("ssl" if port == 465 else "starttls")
    return {"address": values["indirizzo"], "smtp_host": host, "smtp_port": port, "security": security,
            "imap_host": values.get("imap_host") or imap.get("host"), "imap_port": int(imap.get("porta") or 993)}


def _verify_email(spec: ConnectorSpec, values: dict[str, str]) -> ConnectorSetupCheck:
    from searchjob.applications import mail_check
    from searchjob.applications.models import MailAccount

    result = mail_check.check_account(MailAccount(**_mail_data(spec, values)), values["password"])  # invio e lettura
    return ConnectorSetupCheck(ok=result.ok, message=result.message)


def _save_email(session: Session, user: Any, spec: ConnectorSpec, values: dict[str, str]) -> ConnectorSetupSaved:
    from searchjob.applications import mail_accounts, mail_check

    try:
        data = _mail_data(spec, values)
        account = mail_accounts.save_account(session, user.id, data,
                                             mail_check.clean_password(values["password"], data["smtp_host"]))
    except mail_accounts.AccountTaken:
        raise SetupError(409, "Questo indirizzo è già configurato da un altro utente") from None
    return ConnectorSetupSaved(kind="email", id=account.address,
                               message="Account salvato: lo trovi anche in Candidature › Email candidature")


# --- ricerca web ---

def _verify_web(item_id: str, spec: ConnectorSpec, values: dict[str, str]) -> ConnectorSetupCheck:
    from searchjob.jobs import websearch

    backend = websearch.backend_for(item_id, _secret(spec, values))
    results = backend.search(PROBE_QUERY, 3)
    if backend.last_error or not results:
        return ConnectorSetupCheck(ok=False, message=backend.last_error or "Nessun risultato: controlla la chiave")
    return ConnectorSetupCheck(ok=True, message=f"Ricerca riuscita: {len(results)} risultati di prova")


def _store_secrets(spec: ConnectorSpec, values: dict[str, str]) -> list[Any]:
    stored = _global_secrets(spec, values)
    for f in stored:
        vault.put_secret(f.cassaforte or "", values[f.id])
    return stored


def _save_web(spec: ConnectorSpec, values: dict[str, str]) -> ConnectorSetupSaved:
    stored = _store_secrets(spec, values)
    if not stored:
        return ConnectorSetupSaved(kind="nessuno", message=f"{spec.nome} funziona senza chiave: nulla da salvare")
    return ConnectorSetupSaved(kind="chiave", message=f"Chiave di {spec.nome} salvata nella cassaforte")


# --- strumenti MCP ---

def _mcp_connector(spec: ConnectorSpec, values: dict[str, str], user: Any) -> Any:
    from searchjob.connectors import service
    from searchjob.connectors.models import Connector

    try:
        if spec.tipo == "mcp_remoto":
            url = fill([spec.url or ""], values)[0]
            service.check_url(url)
            if service.is_local(url) and not user.is_superuser:
                raise SetupError(403, "Solo l'amministratore può collegare un servizio su questa macchina")
            return Connector(owner_id=user.id, name=spec.nome, transport="http", url=url, enabled=False)
        return Connector(owner_id=user.id, name=spec.nome, transport="stdio", command=fill(spec.comando or [], values),
                         enabled=False)
    except ValueError as exc:
        raise SetupError(422, str(exc)) from None


def _verify_mcp(spec: ConnectorSpec, values: dict[str, str], user: Any) -> ConnectorSetupCheck:
    from searchjob.connectors import mcp_client

    conn = _mcp_connector(spec, values, user)
    try:
        tools = mcp_client.list_tools(conn, _secret(spec, values))
    except mcp_client.ConnectorError as exc:
        return ConnectorSetupCheck(ok=False, message=f"Collegamento non riuscito: {_short(exc)}")
    return ConnectorSetupCheck(ok=True, message=f"Collegamento riuscito: {len(tools)} strumenti",
                               tools=[t["name"] for t in tools])


def _save_mcp(session: Session, user: Any, spec: ConnectorSpec, values: dict[str, str]) -> ConnectorSetupSaved:
    from searchjob.connectors import service

    conn, token = _mcp_connector(spec, values, user), _secret(spec, values)
    if token:
        vault.put_secret(f"connector:{conn.id}", token)
    session.add(conn)
    session.commit()
    session.refresh(conn)
    service.verify(session, conn)
    return ConnectorSetupSaved(kind="connettore", id=str(conn.id),
                               message="Connettore aggiunto spento: attivalo quando la verifica è riuscita")


# --- portali di lavoro (fonti) ---

def _blocked_note(session: Session) -> str | None:
    from searchjob.jobs.limits import limits

    if limits(session).blocked_list:
        return ("Indeed è nella «Lista dei portali che vietano la lettura»: finché la lista è accesa "
                "la fonte non legge nulla (Annunci › Limiti)")
    return None


def _save_source(session: Session, user: Any, item_id: str, spec: ConnectorSpec, values: dict[str, str],
                 profile_id: uuid.UUID | None, accept_terms: bool) -> ConnectorSetupSaved:
    from searchjob.core import audit
    from searchjob.jobs.models import (
        EXCEPTION,
        EXCEPTION_KINDS,
        EXCEPTION_VERSION,
        Source,
    )
    from searchjob.profiles.models import get_owned_profile

    if profile_id is None:
        raise SetupError(422, "Scegli un profilo per aggiungere la fonte")
    profile = get_owned_profile(session, user, profile_id)
    if spec.termini and not accept_terms:
        raise SetupError(409, f"Conferma l'avviso sui termini d'uso: {spec.termini.avviso}")
    kind = spec.adattatore or item_id
    _store_secrets(spec, values)  # es. la chiave di Indeed: solo l'amministratore (controllato in save)
    source = session.exec(select(Source).where(Source.profile_id == profile.id, Source.kind == kind)).first()
    if source is None:  # una fonte già presente tiene il suo stato: se l'utente l'ha spenta resta spenta
        source = Source(profile_id=profile.id, kind=kind, name=spec.nome, config={}, status="attiva")
        session.add(source)
    if spec.termini and kind in EXCEPTION_KINDS and EXCEPTION not in source.config:
        source.config = {**source.config, EXCEPTION: {"accepted_at": datetime.now(UTC).isoformat(),
                                                      "text_version": EXCEPTION_VERSION}}
    if spec.termini:
        audit.record(session, user.full_name or "Amministratore", "termini_accettati",
                     detail={"connettore": item_id, "profilo": str(profile.id), "avviso": spec.termini.avviso})
    session.commit()
    session.refresh(source)
    note = _blocked_note(session)
    return ConnectorSetupSaved(kind="fonte", id=str(source.id),
                               message=f"Fonte aggiunta in Annunci. {note}" if note else "Fonte aggiunta in Annunci")


# --- punti d'ingresso ---

def verify(session: Session, user: Any, item_id: str, raw: dict[str, str]) -> ConnectorSetupCheck:
    spec = spec_for(item_id, admin=user.is_superuser)
    values = _values(spec, raw, admin=user.is_superuser)
    if spec.tipo == "email":
        return _verify_email(spec, values)
    if spec.tipo == "ricerca_web":
        return _verify_web(item_id, spec, values)
    if spec.tipo == "fonte":
        note = _blocked_note(session)
        return ConnectorSetupCheck(ok=note is None, message=note or "Pronta: la fonte si può accendere")
    return _verify_mcp(spec, values, user)


def save(session: Session, user: Any, item_id: str, raw: dict[str, str], *, profile_id: uuid.UUID | None = None,
         accept_terms: bool = False) -> ConnectorSetupSaved:
    spec = spec_for(item_id, admin=user.is_superuser)
    values = _values(spec, raw, admin=user.is_superuser)
    _require_admin(spec, values, user)
    try:
        if spec.tipo == "email":
            return _save_email(session, user, spec, values)
        if spec.tipo == "ricerca_web":
            return _save_web(spec, values)
        if spec.tipo == "fonte":
            return _save_source(session, user, item_id, spec, values, profile_id, accept_terms)
        return _save_mcp(session, user, spec, values)
    except VaultLocked:
        raise SetupError(423, "Sblocca la cassaforte per salvare le credenziali") from None
