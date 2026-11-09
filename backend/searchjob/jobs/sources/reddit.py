"""Recensioni da Reddit con l'API ufficiale (app «script»): facoltativo e spento di default.

Le credenziali stanno nella Cassaforte (`api:reddit`, JSON con client_id, client_secret, username,
password). Si rispettano i limiti dell'API: una ricerca per dominio, al massimo 25 risultati."""

from datetime import UTC, datetime
from typing import Any

import httpx

from searchjob.jobs.reviews import Review

TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
SEARCH_URL = "https://oauth.reddit.com/search"
USER_AGENT = "SearchJob/1.0 (strumento personale di ricerca lavoro)"


def search_reddit(domain: str, *, client: httpx.Client, creds: dict[str, Any]) -> list[Review]:
    token = client.post(TOKEN_URL, auth=(creds["client_id"], creds["client_secret"]),
                        data={"grant_type": "password", "username": creds["username"], "password": creds["password"]},
                        headers={"User-Agent": USER_AGENT})
    token.raise_for_status()
    response = client.get(SEARCH_URL, params={"q": domain, "limit": 25, "sort": "new"},
                          headers={"Authorization": f"bearer {token.json()['access_token']}", "User-Agent": USER_AGENT})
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
