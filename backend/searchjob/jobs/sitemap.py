# Adattato da crawlee-python, src/crawlee/_utils/sitemap.py (Apache-2.0, © Apify, commit 080a7fc del 05/12/2026):
# `_XMLSaxSitemapHandler`, `_SitemapExpatParser` (entità rifiutate), `_TxtSitemapParser` e la decompressione gzip a
# pezzi con un tetto sulla dimensione decompressa. Differenze: sincrono e senza client HTTP (i byte arrivano da
# `webpolicy.safe_get`, che ha già il suo tetto), niente `yarl`, date tenute come testo ISO, tetto sulle voci, voci
# anche per gli indici (coppie indirizzo e lastmod, come `jsonld.read_sitemap`).
# ultimate-sitemap-parser (GPL-3.0) non si usa: c'è l'equivalente Apache qui sopra (regola (b) di AGENTS.md).
"""Sitemap generiche (spec js-formati §5): XML (`urlset` e `sitemapindex`), testo, gzip. Si leggono a pezzi con un
tetto sulla dimensione decompressa (una bomba gzip si ferma lì) e sul numero di voci; una dichiarazione di entità
XML (billion laughs) fa scartare il file."""

import re
import xml.parsers.expat
import zlib
from codecs import getincrementaldecoder
from dataclasses import dataclass, field
from xml.sax import SAXException
from xml.sax.expatreader import ExpatParser
from xml.sax.handler import ContentHandler

MAX_SIZE = 50 * 1024 * 1024  # byte decompressi, come il protocollo delle sitemap: oltre si taglia
CHUNK = 1024 * 1024  # byte decompressi passati al parser per volta: la memoria resta piatta
MAX_ENTRIES = 50_000  # voci di una sitemap, come il protocollo
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


@dataclass
class Read:
    """Voci (indirizzo, lastmod ISO o None) e tipo; `ok` è falso se il file è rotto o tagliato a un tetto: le voci
    lette fin lì restano."""
    entries: list[tuple[str, str | None]] = field(default_factory=list)
    index: bool = False
    ok: bool = True


class _Full(Exception):  # noqa: N818 - segnale interno: tetto delle voci raggiunto
    pass


class _Handler(ContentHandler):
    def __init__(self, out: Read) -> None:
        super().__init__()
        self.out, self.root = out, ""
        self.tag: str | None = None
        self.buffer: list[str] = []
        self.loc: str | None = None
        self.lastmod: str | None = None
        self.stack: list[str] = []  # elementi aperti: `loc` conta solo come figlio diretto di `url`/`sitemap`

    def startElement(self, name: str, attrs: object) -> None:  # noqa: N802 - nome di xml.sax
        name = name.rsplit(":", 1)[-1]
        if not self.root:
            self.root = name
            self.out.index = name == "sitemapindex"
        parent = self.stack[-1] if self.stack else ""
        self.stack.append(name)
        # `image:loc` (Yoast) e simili stanno più in basso, dentro `image:image`: non sono l'indirizzo della pagina
        if name in ("loc", "lastmod") and parent in ("url", "sitemap"):
            self.tag, self.buffer = name, []

    def characters(self, content: str) -> None:
        if self.tag:  # expat spezza un testo in più chiamate: si unisce alla fine
            self.buffer.append(content)

    def endElement(self, name: str) -> None:  # noqa: N802
        name = name.rsplit(":", 1)[-1]
        if self.stack:
            self.stack.pop()
        if name == self.tag:
            text = "".join(self.buffer).strip()
            if name == "loc":
                self.loc = text or None
            else:
                self.lastmod = text if _DATE.match(text) else None
            self.tag = None
        if name in ("url", "sitemap") and self.root in ("urlset", "sitemapindex"):
            if self.loc:
                _add(self.out, self.loc, self.lastmod)
            self.loc = self.lastmod = None


def _add(out: Read, loc: str, lastmod: str | None) -> None:
    if len(out.entries) >= MAX_ENTRIES:
        raise _Full
    out.entries.append((loc, lastmod))


class _Expat(ExpatParser):
    """Parser expat che rifiuta le dichiarazioni di entità: una sitemap non ne ha, e poche righe di entità annidate
    diventano gigabyte di testo."""

    def reset(self) -> None:
        super().reset()
        self._parser.EntityDeclHandler = self._refuse  # type: ignore[attr-defined]

    def _refuse(self, name: str, *_args: object) -> None:
        raise ValueError(f"dichiarazione di entità nella sitemap: {name!r}")


class _Text:
    """Sitemap di testo: un indirizzo per riga."""

    def __init__(self, out: Read) -> None:
        self.out, self.buffer = out, ""
        self.decoder = getincrementaldecoder("utf-8-sig")(errors="replace")  # senza BOM sulla prima riga

    def feed(self, data: bytes) -> None:
        self.buffer += self.decoder.decode(data)
        *lines, self.buffer = self.buffer.split("\n")
        for line in lines:
            self._line(line)

    def close(self) -> None:
        self._line(self.buffer + self.decoder.decode(b"", final=True))
        self.buffer = ""

    def _line(self, line: str) -> None:
        url = line.strip()
        if url.startswith(("http://", "https://")):
            _add(self.out, url, None)


def _parser(first: bytes, out: Read) -> _Text | _Expat:
    """XML se il contenuto comincia con «<», altrimenti testo: si guarda il file e non il tipo dichiarato, che i siti
    sbagliano spesso (sitemap XML servite come text/plain)."""
    if first.removeprefix(b"\xef\xbb\xbf").lstrip()[:1] != b"<":
        return _Text(out)
    parser = _Expat()
    parser.setContentHandler(_Handler(out))
    return parser


def parse(data: bytes) -> Read:
    """Voci della sitemap (XML o testo, anche gzip) lette a pezzi. Mai un'eccezione: un file rotto, una bomba o una
    sitemap oltre i tetti danno `ok=False` con le voci lette fino a lì."""
    out = Read()
    parser: _Text | _Expat | None = None
    gzipped = data[:2] == b"\x1f\x8b"
    decompressor = zlib.decompressobj(zlib.MAX_WBITS | 16) if gzipped else None
    pending: bytes | memoryview = memoryview(data)
    size = 0
    try:
        while pending:
            if size >= MAX_SIZE:
                out.ok = False  # tetto della dimensione decompressa: il resto non si legge
                return out
            room = min(MAX_SIZE - size, CHUNK)
            if decompressor is not None:
                piece = decompressor.decompress(pending, room)
                pending = decompressor.unconsumed_tail
                if not piece and not decompressor.eof and not pending:
                    break  # gzip troncato
            else:
                piece, pending = bytes(pending[:room]), pending[room:]
            size += len(piece)
            if parser is None and piece.strip():
                parser = _parser(piece, out)
            if parser is not None:
                parser.feed(piece)
            if decompressor is not None and decompressor.eof:
                break  # fine del gzip: altri byte sarebbero spazzatura in coda
        if decompressor is not None and not decompressor.eof:
            out.ok = False
        if parser is None:
            out.ok = False  # file vuoto
        else:
            parser.close()
    except _Full:
        out.ok = False
    except (SAXException, ValueError, zlib.error):
        out.ok = False  # XML rotto, entità dichiarate o gzip guasto
    return out


def xml_without_entities(data: bytes) -> bool:
    """Vero se `data` è XML ben formato senza dichiarazioni di entità. Controllo fatto da expat, che legge la codifica
    dichiarata (anche UTF-16): una ricerca di «<!ENTITY» sui byte non la vedrebbe. Lo usano anche i feed."""
    parser = xml.parsers.expat.ParserCreate()

    def refuse(*_args: object) -> None:
        raise ValueError("dichiarazione di entità")

    parser.EntityDeclHandler = refuse
    try:
        parser.Parse(data or b"", True)
    except (ValueError, xml.parsers.expat.ExpatError):
        return False
    return True
