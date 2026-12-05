# Adattato da job-radar-agent/job_radar/sources/email_alerts.py (parser HTML, ripiego) e
# JobRadar/jobradar/sources/email_alerts.py (tabella dei portali con regex degli ID annuncio)
"""Avvisi email dei portali: estrae gli annunci dall'HTML, senza conservare il corpo dell'email."""

import re
from datetime import UTC, datetime, timedelta
from email.utils import parseaddr
from html.parser import HTMLParser
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit

import httpx
from sqlmodel import Session, select

from searchjob.applications.models import MailAccount
from searchjob.core import clock
from searchjob.core.db import engine
from searchjob.core.errors import friendly
from searchjob.core.vault import vault
from searchjob.jobs.models import Source
from searchjob.jobs.sources.base import RawJob, SearchQuery, SourceNeedsSetup
from searchjob.mail import imap
from searchjob.profiles.models import Profile

WINDOW_DAYS = 7

# dominio del mittente -> (portale, regex del link annuncio, regex dell'ID annuncio)
# I layout dei portali italiani sono ricostruiti dal markup pubblico: da verificare con email reali.
SENDERS: dict[str, tuple[str, re.Pattern[str], re.Pattern[str]]] = {
    "linkedin.com": ("linkedin", re.compile(r"linkedin\.com/(?:comm/)?jobs/view/", re.I),
                     re.compile(r"jobs/view/(?:[^/?]*-)?(\d+)", re.I)),
    "indeed.com": ("indeed", re.compile(r"indeed\.[a-z.]+/(?:rc/clk|viewjob|m/viewjob|pagead/clk)|[?&]jk=", re.I),
                   re.compile(r"[?&](?:jk|vjk)=([a-f0-9]+)", re.I)),
    "indeed.it": ("indeed", re.compile(r"indeed\.[a-z.]+/(?:rc/clk|viewjob|m/viewjob|pagead/clk)|[?&]jk=", re.I),
                  re.compile(r"[?&](?:jk|vjk)=([a-f0-9]+)", re.I)),
    "infojobs.it": ("infojobs", re.compile(r"infojobs\.it/.+/of-i[a-z0-9]+", re.I),
                    re.compile(r"/of-i([a-z0-9]+)", re.I)),
    "jobrapido.com": ("jobrapido", re.compile(r"jobrapido\.com/(?:jobpreview|.*[?&]advId=)", re.I),
                      re.compile(r"(?:jobpreview/|advId=)(\d+)", re.I)),
    "subito.it": ("subito", re.compile(r"subito\.it/offerte-lavoro/", re.I),
                  re.compile(r"-(\d{6,})\.htm", re.I)),
    "randstad.it": ("randstad", re.compile(r"randstad\.it/offerte-lavoro/", re.I),
                    re.compile(r"_(\w{6,})/?(?:\?|$)", re.I)),
    "adecco.it": ("adecco", re.compile(r"adecco\.it/(?:offerte-lavoro|annunci)/", re.I),
                  re.compile(r"/(\w{6,})/?(?:\?|$)", re.I)),
    "gigroup.it": ("gigroup", re.compile(r"gigroup\.it/offerte-lavoro/", re.I),
                   re.compile(r"/(\d{5,})/?(?:\?|$)", re.I)),
    "manpower.it": ("manpower", re.compile(r"manpower\.it/.*(?:offert|job)", re.I),
                    re.compile(r"/(\d{5,})/?(?:\?|$)", re.I)),
    "lavoro.gov.it": ("siisl", re.compile(r"lavoro\.gov\.it/.*(?:offert|vacanc)", re.I),
                      re.compile(r"[?&/](?:id=)?(\d{5,})", re.I)),
}
_TRACKING = re.compile(r"^(utm_\w+|trk\w*|trackingid|ref\w*|src|source|from|campaign\w*|mc_\w+|gclid|fbclid)$", re.I)
_GENERIC = {"", "view job", "vedi offerta", "learn more", "unsubscribe", "privacy", "candidati",
            "apply now", "view", "annulla iscrizione", "vedi tutte le offerte"}


class _Items(HTMLParser):
    """HTML appiattito in elementi ordinati: ('a', href, [testi dentro l'<a> esterno]) e ('t', testo).
    LinkedIn annida un <a> dentro la scheda: i link interni confluiscono in quello esterno."""

    def __init__(self) -> None:
        super().__init__()
        self.items: list[tuple[Any, ...]] = []
        self._href = ""
        self._chunks: list[str] = []
        self._depth = 0
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip += 1
        elif tag == "a":
            if self._depth == 0:
                self._href, self._chunks = dict(attrs).get("href") or "", []
            self._depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
        elif tag == "a" and self._depth:
            self._depth -= 1
            if self._depth == 0:
                self.items.append(("a", self._href, self._chunks))

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if self._skip or not text:
            return
        if self._depth:
            self._chunks.append(text)
        else:
            self.items.append(("t", text))


def _after(items: list[tuple[Any, ...]], i: int, n: int = 2) -> list[str]:
    out: list[str] = []
    for it in items[i + 1:]:
        if it[0] == "a" or len(out) == n:
            break
        out.append(it[1])
    return out


def _extract(board: str, items: list[tuple[Any, ...]], i: int) -> tuple[str, str, str] | None:
    chunks = [c for c in items[i][2] if c.lower() not in _GENERIC]
    if not chunks:
        return None
    if board == "linkedin" and len(chunks) > 1:  # scheda: titolo, "Azienda · Luogo"
        company, _, location = chunks[1].partition("·")
        return chunks[0], company.strip(), location.strip()
    rest = chunks[1:3] if len(chunks) > 1 else _after(items, i)
    return chunks[0], rest[0] if rest else "", rest[1] if len(rest) > 1 else ""


def _stable_url(board: str, href: str, native: str | None) -> str:
    u = urlsplit(href)
    if board == "linkedin" and native:
        return f"https://www.linkedin.com/jobs/view/{native}/"
    if board == "indeed" and native:
        return f"https://{u.netloc}/viewjob?jk={native}"
    query = urlencode([(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
                       if not _TRACKING.match(k)])  # l'ID dell'annuncio può stare nella query (SIISL, Jobrapido)
    return f"{u.scheme}://{u.netloc}{u.path}" + (f"?{query}" if query else "")


def _sender(msg: imap.AlertMessage) -> tuple[str, str]:
    name, addr = parseaddr(msg.sender)
    return name, addr.rsplit("@", 1)[-1].lower()


def parse_alert(msg: imap.AlertMessage) -> list[RawJob]:
    """Non solleva mai: con un layout sconosciuto restituisce oggetto + primo link come annuncio."""
    sender_name, domain = _sender(msg)
    key = next((d for d in SENDERS if domain == d or domain.endswith("." + d)), None)
    now = datetime.now(UTC)
    jobs: list[RawJob] = []
    first_link = ""
    try:
        parser = _Items()
        parser.feed(msg.html or "")
        if key:
            board, link_re, id_re = SENDERS[key]
            seen: set[str] = set()
            for i, it in enumerate(parser.items):
                if it[0] != "a" or not it[1].startswith("http"):
                    continue
                first_link = first_link or it[1]
                if not link_re.search(it[1]) or not (found := _extract(board, parser.items, i)):
                    continue
                m = id_re.search(it[1])
                native = m.group(1) if m else None
                url = _stable_url(board, it[1], native)
                if url in seen:
                    continue
                seen.add(url)
                title, company, location = found
                jobs.append(RawJob(source_kind="email_alert", fetched_at=now, title=title,
                                   company=company or None, location=location or None, url=url,
                                   external_id=f"{board}:{native}" if native else None,
                                   posted_at=msg.date.isoformat() if msg.date else None,
                                   raw={"board": board}))
        else:
            first_link = next((it[1] for it in parser.items if it[0] == "a" and it[1].startswith("http")), "")
    except Exception:  # noqa: BLE001 - HTML rotto: si passa al ripiego
        jobs = []
    if not jobs:
        found_link = re.search(r"https?://[^\s\"'<>]+", (msg.html or "") + " " + (msg.text or ""))
        link = first_link or (found_link.group(0) if found_link else "")
        if link and msg.subject:
            jobs = [RawJob(source_kind="email_alert", fetched_at=now, title=msg.subject,
                           company=None if key else (sender_name or None), url=link,
                           posted_at=msg.date.isoformat() if msg.date else None,
                           raw={"board": SENDERS[key][0] if key else domain, "ripiego": True})]
    return jobs


def _account(session: Session, source: Source) -> MailAccount:
    """Solo un account del proprietario del profilo: mai la casella di un altro utente."""
    profile = session.get(Profile, source.profile_id)
    owner = profile.owner_id if profile else None
    accounts = select(MailAccount).where(MailAccount.owner_id == owner)
    if address := source.config.get("address"):
        accounts = accounts.where(MailAccount.address == address)
    account = session.exec(accounts).first() if owner else None
    if account is None:
        raise SourceNeedsSetup("Configura prima l'account email in Impostazioni → Email candidature")
    return account


class EmailAlertAdapter:
    kind = "email_alert"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        with Session(engine) as session:
            account = _account(session, source)
        password = vault.get_secret(f"smtp:{account.address}") or ""
        # giorno a Roma dell'ultima lettura con un giorno di margine (come mail/replies.py): IMAP SINCE confronta solo
        # la data, nel fuso del server; i doppioni li toglie la deduplica degli annunci
        since = (clock.local_date(source.last_run_at) - timedelta(days=1) if source.last_run_at
                 else clock.today_rome() - timedelta(days=WINDOW_DAYS))
        folder = source.config.get("folder") or account.alerts_folder
        try:
            messages = imap.fetch_alert_messages(account, password, folder, since)
        except imap.ImapLoginRefused as exc:
            raise RuntimeError(str(exc)) from None  # messaggio con il consiglio per il server, senza segreti
        except Exception as exc:
            raise RuntimeError(f"Lettura IMAP non riuscita ({friendly(exc)}). Controlla server, "
                               "cartella e password per app") from None
        return [job for msg in messages for job in parse_alert(msg)]
