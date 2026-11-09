"""Regole per le richieste web automatiche: portali da non leggere mai e indirizzi non pubblici."""

import ipaddress
from urllib.parse import urlsplit

from searchjob.jobs.dedup import is_aggregator

# Portali con termini d'uso che vietano la lettura automatica: per loro si usano solo gli avvisi email
NEVER_READ = ("linkedin.com", "indeed.com", "indeed.it", "infojobs.it", "glassdoor.it", "glassdoor.com",
              "monster.it", "facebook.com", "instagram.com")


def host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def private(url: str) -> bool:
    """Indirizzi non pubblici (questa macchina, rete di casa) o schemi diversi da http/https."""
    parts = urlsplit(url)
    name = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not name or name == "localhost" or name.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(name)
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved


def never_read(url: str) -> bool:
    name = host(url)
    return private(url) or any(name == d or name.endswith("." + d) for d in NEVER_READ) or is_aggregator(url)
