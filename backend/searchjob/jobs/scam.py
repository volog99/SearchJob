# Segnali adattati da career-ops/modes/oferta-signals/* (verifica agenzia, trasparenza, contratti) e dagli
# schemi di truffa italiani più diffusi (task scam, gruppi Telegram, depositi, money muling)
"""Segnali di possibile truffa negli annunci: regole locali, nessuna AI."""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from searchjob.jobs.models import JobPosting
from searchjob.jobs.vat import invalid_vat

REFERENCE = Path(__file__).resolve().parents[3] / "data-static" / "stipendi-riferimento.yaml"
FREE_MAIL = {"gmail.com", "libero.it", "hotmail.com", "hotmail.it", "yahoo.com", "yahoo.it", "outlook.com",
             "outlook.it", "live.com", "live.it", "virgilio.it", "tiscali.it", "alice.it", "icloud.com", "email.it"}
ANONYMOUS = "Annuncio anonimo: azienda non indicata (vietato dall'art. 9 d.lgs. 276/2003)"

RULES = Path(__file__).parent / "data" / "scam_rules.yaml"
POLICE_LINK = "https://www.commissariatodips.it"


@lru_cache
def scam_rules() -> dict:
    return yaml.safe_load(RULES.read_text(encoding="utf-8")) or {}


def _fold(text: str) -> str:
    folded = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in folded if not unicodedata.combining(c))


@lru_cache
def _reference() -> dict[str, dict[str, list[float]]]:
    return yaml.safe_load(REFERENCE.read_text(encoding="utf-8")) or {}


def _salary_flag(posting: JobPosting) -> str | None:
    top = posting.salary_max or posting.salary_min
    if not top:
        return None
    unit = "ral" if posting.salary_unit == "ral" or top >= 10_000 else "netto_mese"
    title = _fold(posting.title or "")
    band = next((b for key, b in _reference().items() if key in title), None)
    if band and unit in band and top > 2 * band[unit][1]:
        return (f"Stipendio molto oltre la media del ruolo ({top:,.0f} contro un massimo indicativo di "
                f"{band[unit][1]:,.0f}): spesso è un'esca").replace(",", ".")
    return None


def _email_flag(posting: JobPosting) -> str | None:
    email_domain = (posting.apply_email or "").rsplit("@", 1)[-1].lower()
    site = (urlsplit(posting.url or "").hostname or "").lower().removeprefix("www.")
    if email_domain in FREE_MAIL and site and site != email_domain and posting.company:
        name = re.sub(r"[^a-z0-9]", "", _fold(posting.company).split(" ")[0])
        if name and name in site.replace("-", "").replace(".", ""):
            return "Email di candidatura generica (es. gmail) per un'azienda con un sito proprio: verifica il contatto"
    name = re.sub(r"(srls|srl|spa|snc|sas)$", "", re.sub(r"[^a-z0-9]", "", _fold(posting.company or "")))
    related = _matches(email_domain, [site]) or _matches(site, [email_domain])  # careers.x.com ~ x.com
    if (email_domain and site and email_domain not in FREE_MAIL and not related
            and len(name) >= 4 and name in email_domain.replace("-", "").replace(".", "")):
        return (f"Email con un dominio simile ma diverso dal sito dell'azienda ({email_domain}): "
                "verifica il contatto sul sito ufficiale")
    return None


def scam_signals(posting: JobPosting, text: str) -> list[str]:
    flags: list[str] = []
    if not (posting.company or "").strip() and (posting.description or "").strip():
        flags.append(ANONYMOUS)  # senza il testo dell'annuncio (es. solo l'oggetto di un avviso) non si giudica
    folded = _fold(text)
    rules = scam_rules()
    flags += [r["label"] for r in rules.get("patterns", []) if re.search(r["pattern"], folded, re.I)]
    flags += [f for f in (_salary_flag(posting), _email_flag(posting), _brand_flag(posting)) if f]
    domain = _posting_domain(posting)
    # si giudica chi pubblica (azienda), non il testo: un CAF che cita l'INPS non si spaccia per l'INPS
    if domain and (violation := official_domain_violation(domain, posting.company or "")):
        flags.append(violation)
    # solo il controllo locale: «non iscritta al VIES» non è mai un segnale (in Italia l'iscrizione è facoltativa)
    if wrong := invalid_vat(text):
        flags.append(f"La partita IVA scritta nell'annuncio ({wrong}) non è valida: controlla chi sta assumendo")
    return list(dict.fromkeys(flags))


def _matches(domain: str, allowed: list[str]) -> bool:
    domain = domain.lower().strip(".")
    return any(domain == d or domain.endswith("." + d) for d in allowed)


def _posting_domain(posting: JobPosting) -> str:
    if posting.apply_email and "@" in posting.apply_email:
        return posting.apply_email.rsplit("@", 1)[-1].lower()
    return (urlsplit(posting.apply_url or "").hostname or "").lower().removeprefix("www.")


def _brand_flag(posting: JobPosting) -> str | None:
    """Marchi noti usati con un'email o un sito che non sono i loro (falsi recruiter)."""
    domain = _posting_domain(posting)
    if not domain:
        return None
    for brand, domains in scam_rules().get("brands", {}).items():
        if re.search(rf"\b{re.escape(_fold(brand))}\b", _fold(posting.company or "")) \
                and not _matches(domain, domains):  # «consegne per Amazon» di un partner non è un falso
            return f"Si presenta come {brand} ma usa un dominio non ufficiale ({domain}): verifica sul sito ufficiale"
    return None


def official_domain_violation(sender_domain: str, text: str) -> str | None:
    """Messaggi che si presentano come INPS, SIISL, ANPAL o Ministero da domini diversi da quelli ufficiali."""
    folded, rules = _fold(text), scam_rules()
    named = [n for n, pattern in rules.get("institutions", {}).items() if re.search(pattern, folded)]
    if not named or any(_matches(sender_domain, rules["official_domains"].get(n, [])) for n in named):
        return None  # nessun ente citato, o mittente ufficiale per almeno uno degli enti citati
    return (f"Si presenta come {named[0]} ma arriva da {sender_domain}, che non è un dominio ufficiale: "
            f"non rispondere e segnala a {POLICE_LINK}")
