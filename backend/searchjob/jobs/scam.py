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

REFERENCE = Path(__file__).resolve().parents[3] / "data-static" / "stipendi-riferimento.yaml"
FREE_MAIL = {"gmail.com", "libero.it", "hotmail.com", "hotmail.it", "yahoo.com", "yahoo.it", "outlook.com",
             "outlook.it", "live.com", "live.it", "virgilio.it", "tiscali.it", "alice.it", "icloud.com", "email.it"}
ANONYMOUS = "Annuncio anonimo: azienda non indicata (vietato dall'art. 9 d.lgs. 276/2003)"

_PATTERNS = [
    (r"whats\s?app|telegram", "Contatto solo via WhatsApp/Telegram"),
    (r"\b(pagare|versare|bonifico|quota d.iscrizione|corso a pagamento|anticipo)\b", "Richiesta di denaro"),
    (r"(copia|foto|scansione)[^.]{0,40}(documento|carta d.identit|passaporto|patente)",
     "Documenti d'identità chiesti subito"),
    (r"guadagn\w+ (fino a|oltre) \d", "Guadagni promessi irrealistici"),
    (r"(mi piace|like|recension\w*|visualizzazion\w*|video)[^.]{0,60}(pagat|retribu|compens|guadagn)"
     r"|(pagat|guadagn)\w*[^.]{0,60}(mi piace|like|recension|video)",
     "Lavoro a «task» (mi piace, recensioni o video pagati): schema di truffa noto"),
    (r"(gruppo|canale|chat)\s+(whats\s?app|telegram)|(whats\s?app|telegram)\s+(group|gruppo)",
     "Ingresso in un gruppo WhatsApp/Telegram per ricevere i compiti"),
    (r"(deposito|ricarica|attivazione|sblocc\w+)[^.]{0,40}(\d+\s?(€|euro)|a pagamento|di attivazione)"
     r"|deposito di attivazione",
     "Deposito o «attivazione» a pagamento"),
    (r"(acquist\w+|compra\w*|pagare|costo)[^.]{0,40}(kit|corso|materiale|formazione)[^.]{0,40}(\d+\s?(€|euro))"
     r"|(kit|corso|materiale|formazione)[^.]{0,40}(obbligatori\w*)?[^.]{0,20}a pagamento"
     r"|(kit|corso|materiale|formazione)[^.]{0,60}\d+\s?(€|euro)",
     "Corsi o materiali a pagamento per iniziare"),
    (r"(ricev\w+|accredit\w+)[^.]{0,40}(bonific\w+|pagament\w+|denaro|soldi)[^.]{0,80}(gir\w+|trasfer\w+|inoltr\w+)",
     "Ricevere e girare bonifici (money muling): reato, non un lavoro"),
    (r"senza colloquio|nessun colloquio|nessun contratto|senza contratto",
     "Offerta senza colloquio o senza contratto"),
]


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
    return None


def scam_signals(posting: JobPosting, text: str) -> list[str]:
    flags: list[str] = []
    if not (posting.company or "").strip() and (posting.description or "").strip():
        flags.append(ANONYMOUS)  # senza il testo dell'annuncio (es. solo l'oggetto di un avviso) non si giudica
    folded = _fold(text)
    flags += [label for pattern, label in _PATTERNS if re.search(pattern, folded, re.I)]
    flags += [f for f in (_salary_flag(posting), _email_flag(posting)) if f]
    return list(dict.fromkeys(flags))
