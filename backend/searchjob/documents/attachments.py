"""Link agli allegati in una pagina d'annuncio (spec JS e formati §6): PDF, Word, ODT, RTF, Excel, ODS e immagini,
riconosciuti dall'estensione nel percorso o in un parametro (`scarica.php?file=bando.pdf`). Si offrono all'utente;
il file si scarica e si controlla (`filecheck`) solo quando lui chiede di salvarlo."""

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import parse_qsl, unquote, urljoin, urlsplit, urlunsplit

from searchjob.documents.filecheck import ALLOWED

MAX_LINKS = 20
MAX_NAME = 120
_UNSAFE_NAME = re.compile(r'[\x00-\x1f\x7f<>:"/\\|?*]+')


@dataclass(frozen=True)
class Link:
    url: str
    name: str  # nome del file salvato nei documenti
    label: str  # testo del link nella pagina


class _Anchors(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.found: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            self._close()
            self._href = dict(attrs).get("href")

    def handle_endtag(self, tag: str) -> None:
        if tag == "a":
            self._close()

    def handle_data(self, data: str) -> None:
        if self._href is not None and sum(map(len, self._text)) < 500:
            self._text.append(data)

    def _close(self) -> None:
        if self._href:
            self.found.append((self._href, " ".join("".join(self._text).split())))
        self._href, self._text = None, []


def _clean(name: str) -> str:
    stem, ext = name.rsplit(".", 1)
    stem = _UNSAFE_NAME.sub(" ", stem).strip(" .") or "allegato"
    return f"{stem[:MAX_NAME - len(ext) - 1]}.{ext.lower()}"


def file_name(url: str) -> str | None:
    """Nome del file se il link porta a un tipo ammesso, None altrimenti."""
    parts = urlsplit(url)
    for candidate in [parts.path, *(value for _, value in parse_qsl(parts.query))]:
        name = unquote(candidate).replace("\\", "/").rsplit("/", 1)[-1].strip()
        if "." in name and "." + name.rsplit(".", 1)[-1].lower() in ALLOWED:
            return _clean(name)
    return None


def find_links(html: str, base_url: str) -> list[Link]:
    parser = _Anchors()
    try:
        parser.feed(html)
        parser.close()
    except (AssertionError, ValueError):  # HTML molto rovinato: restano i link letti fin lì
        pass
    parser._close()
    links: dict[str, Link] = {}
    for href, text in parser.found:
        url = urlunsplit(urlsplit(urljoin(base_url, href.strip()))._replace(fragment=""))
        name = file_name(url) if urlsplit(url).scheme in ("http", "https") else None
        if name and url not in links:
            links[url] = Link(url=url, name=name, label=text[:MAX_NAME] or name)
        if len(links) >= MAX_LINKS:
            break
    return list(links.values())
