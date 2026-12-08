"""Dati ufficiali (spec §5): GLEIF (registro LEI e capogruppo, gratis e senza chiave), VIES per la partita IVA
**solo se T7 è unita** (`jobs.check_vat`, import protetto: senza T7 nessuna chiamata), e i link precompilati al
Registro Imprese e, per le agenzie, all'Albo informatico del Ministero del Lavoro (nessuna API gratuita: si aprono a
mano). Solo azienda e agenzia: il nome di una persona non arriva mai a GLEIF né a VIES.
VIES: in Italia l'iscrizione è facoltativa, quindi «non iscritta» è un dato neutro, mai un segnale di rischio."""

from datetime import date, datetime
from typing import Any
from urllib.parse import quote_plus

from searchjob.inquiry.collectors.common import (
    evidence,
    get_json,
    query_name,
    wants_company,
)
from searchjob.inquiry.relevance import name_words
from searchjob.inquiry.types import CollectContext, Evidence, SourceStatus, Subject

GLEIF = "https://api.gleif.org/api/v1/lei-records"
GLEIF_SITE = "gleif.org"
VIES_SITE = "ec.europa.eu"
VIES_LINK = "https://ec.europa.eu/taxation_customs/vies/"
REGISTRY = ("registroimprese.it", "https://www.registroimprese.it/")
ALBO = ("politicheattive.lavoro.gov.it", "https://politicheattive.lavoro.gov.it/albi-informatici/")


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


def _entity(record: dict[str, Any]) -> dict[str, Any]:
    attributes = record.get("attributes") or {}
    return attributes.get("entity") or {}


def _legal_name(record: dict[str, Any]) -> str:
    return str((_entity(record).get("legalName") or {}).get("name") or "")


def _same_name(record: dict[str, Any], subject: Subject) -> bool:
    """Solo un record con lo stesso nome, forma societaria a parte: «ACME FINTA S.R.L.» sì, «ACME FINTA BIS
    HOLDING» no (un'altra società con un nome che lo contiene)."""
    wanted = name_words(subject.name)
    return bool(wanted) and name_words(_legal_name(record)) == wanted


def _gleif_text(record: dict[str, Any], parent: str | None) -> str:
    entity, registration = _entity(record), (record.get("attributes") or {}).get("registration") or {}
    address = entity.get("legalAddress") or {}
    place = ", ".join(p for p in (address.get("city"), address.get("country")) if p)
    status = {"ACTIVE": "attiva", "INACTIVE": "non attiva"}.get(str(entity.get("status") or "").upper(), "")
    parts = [f"Nome legale: {_legal_name(record)}.", f"LEI {record.get('id')}."]
    if status:
        parts.append(f"Entità {status}.")
    if place:
        parts.append(f"Sede legale: {place}.")
    if registration.get("initialRegistrationDate"):
        parts.append(f"Registrata il {str(registration['initialRegistrationDate'])[:10]}.")
    if parent:
        parts.append(f"Capogruppo dichiarata: {parent}.")
    return " ".join(parts)


class OfficialCollector:
    name = "ufficiali"

    def collect(self, subject: Subject, ctx: CollectContext) -> tuple[list[Evidence], list[SourceStatus]]:
        name = query_name(subject.name)
        if not wants_company(subject):
            return [], []
        statuses = [SourceStatus(site=REGISTRY[0], status="saltata", url=REGISTRY[1],
                                 detail=f"nessuna lettura automatica: cerca «{name}» nel Registro Imprese")]
        if subject.kind == "agenzia":
            statuses.append(SourceStatus(site=ALBO[0], status="saltata", url=ALBO[1],
                                         detail=f"cerca «{name}» nell'Albo informatico delle agenzie per il lavoro"))
        found: list[Evidence] = []
        for step, site in ((self._gleif, GLEIF_SITE), (self._vies, VIES_SITE)):
            try:
                ev, status = step(subject, name, ctx)
            except Exception:  # noqa: BLE001 - contratto: un errore resta su quella fonte
                ev, status = [], SourceStatus(site=site, status="errore", detail="lettura non riuscita")
            found += ev
            if status is not None:
                statuses.append(status)
        return found, statuses

    def _gleif(self, subject: Subject, name: str, ctx: CollectContext) -> tuple[list[Evidence], SourceStatus]:
        link = f"https://search.gleif.org/#/search/simpleSearch={quote_plus(name)}"
        data, status = get_json(ctx, GLEIF, site=GLEIF_SITE, link=link, params={
            "filter[fulltext]": name, "filter[entity.legalAddress.country]": "IT", "page[size]": 5})
        if status is not None:
            return [], status
        records = data.get("data") if isinstance(data, dict) else None
        record = next((r for r in records or [] if isinstance(r, dict) and _same_name(r, subject)), None)
        if record is None:
            return [], SourceStatus(site=GLEIF_SITE, status="vuota", url=link)
        lei = str(record.get("id") or "")
        page = f"https://search.gleif.org/#/record/{lei}"
        parent = None
        if lei and ctx.limiter.pages_left(GLEIF) > 1:  # la capogruppo solo se resta posto per l'altro soggetto
            answer, _ = get_json(ctx, f"{GLEIF}/{lei}/ultimate-parent", site=GLEIF_SITE, link=page)
            parent_record = answer.get("data") if isinstance(answer, dict) else None
            parent = (_legal_name(parent_record) or None) if isinstance(parent_record, dict) else None
        updated = ((record.get("attributes") or {}).get("registration") or {}).get("lastUpdateDate")
        ev = evidence("ufficiali", page, f"Registro LEI (GLEIF): {_legal_name(record)}",
                      _gleif_text(record, parent), site=GLEIF_SITE, published_at=_day(updated))
        return ([ev] if ev else []), SourceStatus(site=GLEIF_SITE, status="letta" if ev else "vuota", url=page)

    def _vies(self, subject: Subject, name: str, ctx: CollectContext) -> tuple[list[Evidence], SourceStatus | None]:
        if not subject.vat:
            return [], None
        try:
            from searchjob.jobs import check_vat  # T7: senza `jobs/vat.py` niente VIES
        except ImportError:
            return [], None
        if VIES_LINK in ctx.blocked or ctx.expired():
            return [], SourceStatus(site=VIES_SITE, status="saltata", url=VIES_LINK, detail="tempo finito")
        with ctx.limiter.slot(VIES_LINK, ctx.deadline) as ok:
            if not ok:
                return [], SourceStatus(site=VIES_SITE, status="saltata", url=VIES_LINK, detail="tempo finito")
            result = check_vat(subject.vat, client=ctx.client)
        state = str(getattr(result, "status", ""))
        if state == "iscritta_vies":
            who = ", ".join(str(p) for p in (getattr(result, "name", None), getattr(result, "city", None)) if p)
            text = f"Partita IVA {subject.vat} iscritta al VIES" + (f": {who}." if who else ".")
        elif state == "non_iscritta_vies":
            text = (f"Partita IVA {subject.vat} non iscritta al VIES: in Italia è facoltativo e non dice se "
                    "l'azienda è attiva.")
        else:
            return [], SourceStatus(site=VIES_SITE, status="errore", url=VIES_LINK,
                                    detail="servizio VIES occupato: riprova più tardi")
        checked = getattr(result, "checked_at", None)
        ev = evidence("ufficiali", VIES_LINK, "Controllo della partita IVA (VIES)", text, site=VIES_SITE,
                      published_at=checked.date() if isinstance(checked, datetime) else None)
        return ([ev] if ev else []), SourceStatus(site=VIES_SITE, status="letta", url=VIES_LINK)
