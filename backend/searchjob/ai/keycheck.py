"""Verifica di una chiave AI (spec Selezione rapida §6.2): esito, modelli offerti e credito se il servizio lo dice.

Nessun testo dell'utente va al provider: si chiede solo l'elenco dei modelli (e il credito per OpenRouter).
"""

from typing import Any

import httpx

from searchjob.ai import preferred, runner, subscription
from searchjob.ai.catalog import ModelInfo, load_catalog
from searchjob.ai.models import ProviderConnection
from searchjob.ai.providers.anthropic import AnthropicProvider
from searchjob.ai.providers.base import Provider, ProviderError
from searchjob.ai.providers.openai_compat import OpenAICompatProvider
from searchjob.ai.recommend import recommend
from searchjob.ai.roles import ordered_roles
from searchjob.catalog.providers import default_url
from searchjob.core.keys_models import KeyCheck

REASONS = {
    "auth": "Chiave non valida o senza permessi",
    "rate_limit": "Quota esaurita o limite raggiunto",
    "unavailable": "Servizio non raggiungibile",
    "bad_request": "Il servizio ha rifiutato la richiesta",
}
TASKS = ("estrazione", "ragionamento", "scrittura", "codice")
LONG_CONTEXT = 100_000


def build_check_provider(conn: ProviderConnection, api_key: str | None) -> Provider:
    if subscription.is_subscription(conn):
        return subscription.provider_for(conn)
    if conn.provider == "anthropic":
        return AnthropicProvider(api_key or "")
    return OpenAICompatProvider(conn.base_url or default_url(conn.provider) or "", api_key,
                                is_local=runner.is_local(conn), name=conn.provider)


make_provider = build_check_provider  # provider per la verifica (sostituito nei test: niente rete)


def models_for_check(provider: Provider) -> list[str]:
    """«Verifica»: l'abbonamento fa anche una chiamata minima (prova il login); gli altri solo l'elenco modelli."""
    verify = getattr(provider, "verify", None)
    return verify() if callable(verify) else provider.list_models()


def make_client() -> httpx.Client:
    return httpx.Client(timeout=10)


def _caps(m: ModelInfo) -> list[str]:
    caps = [name for name, on in (("visione", m.vision), ("strumenti", m.tool_use), ("ricerca web", m.web_search),
                                  ("contesto lungo", m.context >= LONG_CONTEXT), ("locale", m.local)) if on]
    return caps


def _cost(m: ModelInfo) -> str:
    if m.local:
        return "gratis"
    avg = (m.price_in + m.price_out) / 2
    return "€" if avg < 1 else "€€" if avg < 5 else "€€€"


def offers_for(model_ids: list[str]) -> list[dict[str, Any]]:
    """Modelli offerti con capacità, costo e «migliore per» dal catalogo; gli altri «caratteristiche non note»."""
    catalog = {m.id: m for m in load_catalog()}
    known = [catalog[i] for i in model_ids if i in catalog]
    best = {t: max(known, key=lambda m, t=t: m.quality.get(t, 0)).id for t in TASKS if known}
    out = []
    for mid in dict.fromkeys(model_ids):
        m = catalog.get(mid)
        out.append({"id": mid, "label": mid, "kind": "modello", "ok": True, "in_catalog": m is not None,
                    "caps": _caps(m) if m else [], "cost": _cost(m) if m else None,
                    "best_for": [t for t in TASKS if m and m.quality.get(t, 0) >= 8],
                    "star": [t for t in TASKS if best.get(t) == mid]})
    return out


def _openrouter_credit(conn: ProviderConnection, api_key: str | None) -> dict[str, Any]:
    base = (conn.base_url or default_url("openrouter") or "").rstrip("/")
    try:
        with make_client() as client:
            data = client.get(f"{base}/key", headers={"Authorization": f"Bearer {api_key}"}).json().get("data") or {}
    except (httpx.HTTPError, ValueError, AttributeError):
        return {}
    limit, remaining = data.get("limit"), data.get("limit_remaining")
    if remaining is None and limit is not None and data.get("usage") is not None:
        remaining = float(limit) - float(data["usage"])
    if remaining is None:
        return {}
    return {"credit": round(float(remaining), 2), "credit_limit": limit, "credit_unit": "USD"}


def check_ai(conn: ProviderConnection, api_key: str | None) -> KeyCheck:
    """Prova la chiave chiedendo l'elenco dei modelli. Il motivo è sempre un testo fisso: mai chiave o URL."""
    try:
        models = models_for_check(make_provider(conn, api_key))
    except ProviderError as exc:  # abbonamento: i suoi messaggi sono già fissi e dicono come accedere
        reason = str(exc) if subscription.is_subscription(conn) else REASONS.get(exc.kind)
        return KeyCheck(ok=None if exc.kind == "unavailable" else False, reason=reason)
    except Exception:  # noqa: BLE001 - rete o risposta strana: non è colpa della chiave
        return KeyCheck(ok=None, reason=REASONS["unavailable"])
    credit = _openrouter_credit(conn, api_key) if conn.provider == "openrouter" else {}
    return KeyCheck(ok=True, offers=offers_for(models), **credit)


def would_use(model_ids: list[str], level: str, provider: str = "ollama") -> list[dict[str, str | None]]:
    """Per ogni ruolo, il modello che SearchJob sceglierebbe con i soli modelli di questa chiave. Non salva nulla."""
    ids = set(model_ids)
    ollama = provider == "ollama"  # NuExtract si usa solo lì (`runner.catalog_for`)
    available = [m for m in load_catalog() if m.id in ids and (ollama or m.id not in preferred.PREFERRED.values())]
    out: list[dict[str, str | None]] = []
    for spec in ordered_roles(runner.ROLES_DIR):
        rec = recommend(spec.requirements, [m for m in available if m.serves(spec.name)],
                        spec.requirements.level or level)  # type: ignore[arg-type]
        rec = preferred.prefer(spec.name, rec, ollama and preferred.PREFERRED.get(spec.name) in ids)
        out.append({"role": spec.label, "model": rec.best.id if rec.best else None})
    return out
