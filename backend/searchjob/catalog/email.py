"""Server email dal catalogo (`catalog/connectors.yaml`, voci `tipo: email`)."""

from typing import Any

from searchjob.catalog.files import load_yaml


def email_presets() -> dict[str, dict[str, Any]]:
    return {k: v for k, v in load_yaml("connectors.yaml").items() if (v or {}).get("tipo") == "email"}


def imap_for_smtp(smtp_host: str | None) -> str | None:
    """Server IMAP del gestore che usa questo server SMTP (None se il gestore non è in catalogo)."""
    host = (smtp_host or "").lower()
    for item in email_presets().values():
        smtp = (item.get("smtp") or {}).get("host")
        if host and (host == smtp or host in (item.get("smtp_alternativi") or [])):
            return (item.get("imap") or {}).get("host")
    return None
