"""Recensioni da Reddit con l'API ufficiale (app «script»): facoltativo e spento di default.

Le credenziali stanno nella Cassaforte (`api:reddit`, JSON con client_id, client_secret, username,
password). Si rispettano i limiti dell'API: una ricerca per dominio, al massimo 25 risultati."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx

from searchjob.jobs.reviews import Review

TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
SEARCH_URL = "https://oauth.reddit.com/search"
USER_AGENT = "SearchJob/1.0 (strumento personale di ricerca lavoro)"


Check = Callable[[httpx.Response], None]


def search_reddit(domain: str, *, client: httpx.Client, creds: dict[str, Any]) -> list[Review]:
    return _search(domain, domain, client=client, creds=creds, limit=25)


def search_reddit_name(name: str, *, client: httpx.Client, creds: dict[str, Any], limit: int = 10,
                       check: Check | None = None, timeout: float | None = None) -> list[Review]:
    """Post che citano il nome esatto di un'azienda o di un'agenzia (indagine online). `check` vede ogni risposta
    prima che si legga: l'indagine lo usa per riconoscere un blocco e fermarsi senza altri tentativi. `timeout`
    vale per ciascuna delle due richieste (senza: quello del client)."""
    return _search(f'"{name}"', name, client=client, creds=creds, limit=limit, check=check, timeout=timeout)


def _search(query: str, domain: str, *, client: httpx.Client, creds: dict[str, Any], limit: int,
            check: Check | None = None, timeout: float | None = None) -> list[Review]:
    extra: dict[str, Any] = {} if timeout is None else {"timeout": timeout}  # `timeout=None` sarebbe «senza limite»
    token = client.post(TOKEN_URL, auth=(creds["client_id"], creds["client_secret"]),
                        data={"grant_type": "password", "username": creds["username"], "password": creds["password"]},
                        headers={"User-Agent": USER_AGENT}, **extra)
    if check:
        check(token)
    token.raise_for_status()
    response = client.get(SEARCH_URL, params={"q": query, "limit": limit, "sort": "new"},
                          headers={"Authorization": f"bearer {token.json()['access_token']}", "User-Agent": USER_AGENT},
                          **extra)
    if check:
        check(response)
    response.raise_for_status()
    out: list[Review] = []
    for child in response.json().get("data", {}).get("children", []):
        post = child.get("data") or {}
        text = " ".join(x for x in (post.get("title"), post.get("selftext")) if x).strip()
        if not text:
            continue
        created = post.get("created_utc")
        out.append(Review(domain=domain, origin_site="reddit.com", excerpt=text[:600],
                          url="https://www.reddit.com" + str(post.get("permalink") or ""),
                          published_at=datetime.fromtimestamp(created, UTC).date().isoformat() if created else None))
    return out
