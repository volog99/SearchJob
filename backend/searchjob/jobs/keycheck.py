"""Verifica delle chiavi dei servizi non AI (spec Selezione rapida §6.2): una richiesta minima per servizio.

I motivi sono testi fissi in italiano: non contengono mai la chiave né l'indirizzo chiamato.
"""

from collections.abc import Callable
from typing import Any

import httpx

from searchjob.core import keys
from searchjob.core.keys_models import KeyCheck
from searchjob.jobs.sources.reddit import TOKEN_URL, USER_AGENT

TIMEOUT_S = 10
INVALID = "Chiave non valida o senza permessi"
QUOTA = "Quota esaurita o limite raggiunto"
UNREACHABLE = "Servizio non raggiungibile"
MISSING = "Compila tutti i campi della chiave"


def make_client() -> httpx.Client:
    """Client per le verifiche (sostituito nei test: niente rete)."""
    return httpx.Client(timeout=TIMEOUT_S)


def _adzuna(c: httpx.Client, v: dict[str, str]) -> dict[str, Any]:
    c.get("https://api.adzuna.com/v1/api/jobs/it/search/1",
          params={"app_id": v["app_id"], "app_key": v["app_key"], "results_per_page": 1, "what": "magazziniere"}
          ).raise_for_status()
    return {}


def _jooble(c: httpx.Client, v: dict[str, str]) -> dict[str, Any]:
    c.post(f"https://jooble.org/api/{v['api_key']}", json={"keywords": "magazziniere", "page": "1"}).raise_for_status()
    return {}


def _tavily(c: httpx.Client, v: dict[str, str]) -> dict[str, Any]:
    r = c.get("https://api.tavily.com/usage", headers={"Authorization": f"Bearer {v['api_key']}"})
    r.raise_for_status()
    try:
        info = (r.json() or {}).get("key") or {}
        used, limit = info.get("usage"), info.get("limit")
    except (ValueError, AttributeError):
        return {}
    if used is None or limit is None:
        return {}
    return {"credit": float(limit) - float(used), "credit_limit": float(limit), "credit_unit": "ricerche"}


def _brave(c: httpx.Client, v: dict[str, str]) -> dict[str, Any]:
    c.get("https://api.search.brave.com/res/v1/web/search", params={"q": "lavoro", "count": 1},
          headers={"X-Subscription-Token": v["api_key"], "Accept": "application/json"}).raise_for_status()
    return {}


def _places(c: httpx.Client, v: dict[str, str]) -> dict[str, Any]:
    c.post("https://places.googleapis.com/v1/places:searchText", json={"textQuery": "bar Milano", "pageSize": 1},
           headers={"X-Goog-Api-Key": v["api_key"], "X-Goog-FieldMask": "places.id"}).raise_for_status()
    return {}


def _reddit(c: httpx.Client, v: dict[str, str]) -> dict[str, Any]:
    r = c.post(TOKEN_URL, auth=(v["client_id"], v["client_secret"]), headers={"User-Agent": USER_AGENT},
               data={"grant_type": "password", "username": v["username"], "password": v["password"]})
    r.raise_for_status()
    if "access_token" not in (r.json() or {}):  # Reddit risponde 200 con {"error": ...} se le credenziali sono sbagliate
        raise httpx.HTTPStatusError("credenziali", request=r.request, response=httpx.Response(401))
    return {}


ADAPTERS: dict[str, Callable[[httpx.Client, dict[str, str]], dict[str, Any]]] = {
    "adzuna": _adzuna, "jooble": _jooble, "tavily": _tavily, "brave": _brave,
    "google_places": _places, "reddit": _reddit,
}


def _services(service: str, ok: bool | None) -> list[dict[str, Any]]:
    return [{"id": s["id"], "label": s.get("nome") or s["id"], "kind": "servizio", "ok": ok}
            for s in keys.services().get(service, {}).get("servizi") or [] if s.get("id")]


def check_service(service: str, values: dict[str, str]) -> KeyCheck:
    adapter = ADAPTERS.get(service)
    need = keys.fields_of(service)
    if adapter is None:
        return KeyCheck(ok=None, reason="Verifica non disponibile per questo servizio", offers=_services(service, None))
    if not all((values.get(f) or "").strip() for f in need):
        return KeyCheck(ok=False, reason=MISSING, offers=_services(service, False))
    clean = {f: values[f].strip() for f in need}
    try:
        with make_client() as client:
            extra = adapter(client, clean)
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        ok, reason = (None, UNREACHABLE) if code >= 500 else (False, QUOTA if code == 429 else INVALID)
        return KeyCheck(ok=ok, reason=reason, offers=_services(service, ok))
    except (httpx.HTTPError, ValueError):
        return KeyCheck(ok=None, reason=UNREACHABLE, offers=_services(service, None))
    return KeyCheck(ok=True, offers=_services(service, True), **extra)
