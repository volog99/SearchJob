"""Credenziale digitale europea (EDC, Europass): JSON-LD con titolo, ente e data, da tenere fra i Documenti.

Formato verificato sul modello ELM 3 (`http://data.europa.eu/snb/model/context/edc-ap`) e sull'esempio
`euhed-unsigned.json` di dc4eu/educational-pilot: le chiavi possono avere un prefisso (`elm:legalName`) e i testi
sono mappe per lingua (`{"it": …, "en": …}`). Le vecchie EDC firmate in XML non si leggono: si chiede il JSON.
"""

import json
from typing import Any

CREDENTIAL_EXT = {".json", ".jsonld"}
EDC_CONTEXT = "data.europa.eu/snb/model/context"
MAX_JSON = 5 * 1024 * 1024
NOT_EDC = ("Formato non supportato: questo JSON non è una credenziale digitale europea (EDC). "
           "Per importare un CV Europass usa «Importa da LinkedIn o Europass» nel profilo")


def _plain(data: Any) -> Any:
    """Toglie i prefissi delle chiavi (`elm:title` → `title`)."""
    if isinstance(data, dict):
        return {str(k).split(":")[-1]: _plain(v) for k, v in data.items()}
    if isinstance(data, list):
        return [_plain(v) for v in data]
    return data


def _text(value: Any) -> str:
    """Testo da una mappa per lingua: prima l'italiano, poi l'inglese, poi la prima che c'è."""
    if isinstance(value, list):
        return _text(value[0]) if value else ""
    if isinstance(value, dict):
        if "@value" in value:
            return _text(value["@value"])
        for lang in ("it", "en"):
            if value.get(lang):
                return _text(value[lang])
        return next((_text(v) for v in value.values() if v), "")
    return str(value).strip() if value is not None else ""


def _types(data: dict[str, Any]) -> list[str]:
    value = data.get("type") or data.get("@type") or []
    return [str(t) for t in (value if isinstance(value, list) else [value])]


def is_edc(data: dict[str, Any]) -> bool:
    context = json.dumps(data.get("@context", ""))
    return EDC_CONTEXT in context or any("EuropeanDigitalCredential" in t for t in _types(data))


def read_credential(data: bytes) -> str:
    if len(data) > MAX_JSON:
        raise ValueError("File JSON troppo grande per una credenziale")
    try:
        raw = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError(NOT_EDC) from None
    if not isinstance(raw, dict) or not is_edc(raw):
        raise ValueError(NOT_EDC)
    edc = _plain(raw)
    subject = edc.get("credentialSubject") or {}
    subject = subject[0] if isinstance(subject, list) and subject else subject
    subject = subject if isinstance(subject, dict) else {}
    claims = subject.get("hasClaim") or []
    claims = claims if isinstance(claims, list) else [claims]
    issuer = edc.get("issuer") or {}
    lines = ["Credenziale digitale europea (Europass EDC)"]
    if person := " ".join(filter(None, (_text(subject.get("givenName")), _text(subject.get("familyName"))))):
        lines.append(f"Intestata a: {person}")
    if name := _text(issuer.get("legalName") or issuer.get("name")) if isinstance(issuer, dict) else "":
        lines.append(f"Rilasciata da: {name}")
    for claim in claims:
        if not isinstance(claim, dict):
            continue
        lines.append(f"Titolo: {_text(claim.get('title'))}")
        if description := _text(claim.get("description")):
            lines.append(description)
        awarded = claim.get("awardedBy") or {}
        if when := _text(awarded.get("awardingDate")) if isinstance(awarded, dict) else "":
            lines.append(f"Data di rilascio: {when[:10]}")
    if valid := _text(edc.get("validFrom") or edc.get("issued") or edc.get("issuanceDate")):
        lines.append(f"Valida dal: {valid[:10]}")
    return "\n".join(lines)
