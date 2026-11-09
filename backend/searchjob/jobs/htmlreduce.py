# Adattato da crawl4ai 0.9.5 (Apache-2.0), crawl4ai/utils.py: preprocess_html_for_schema.
# Differenze: si tengono anche href, datetime, rel e itemprop (servono alla ricetta) e i fratelli ripetuti
# con la stessa struttura si tagliano oltre 3 invece di deduplicarli per testo.
"""Riduce l'HTML di una pagina pubblica prima di mandarlo all'AI: meno token, stessa struttura."""

from lxml import etree
from lxml import html as lhtml

MAX_CHARS = 30_000
TEXT_MAX = 100
ATTR_MAX = 200
SAME_SIBLINGS = 3
_DROP = ("script", "style", "noscript", "iframe", "canvas", "svg", "video", "audio", "source", "track", "map",
         "area", "head", "link", "meta")
_KEEP = {"id", "class", "name", "type", "value", "href", "datetime", "rel", "itemprop"}


def _cut(text: str | None) -> str | None:
    if text and len(text.strip()) > TEXT_MAX:
        return text.strip()[:TEXT_MAX] + "…"
    return text


def reduce_html(html: str) -> str:
    try:
        tree = lhtml.fromstring(html or "<html></html>",
                                parser=lhtml.HTMLParser(remove_comments=True, remove_blank_text=True))
    except (etree.ParserError, ValueError):
        return (html or "")[:MAX_CHARS]
    for el in tree.xpath("|".join(f"//{t}" for t in _DROP)):
        if el.getparent() is not None:
            el.drop_tree()
    for el in tree.iter():
        if not isinstance(el.tag, str):
            continue
        for name in list(el.attrib):
            if name not in _KEEP and not name.startswith("data-"):
                del el.attrib[name]
            elif len(el.attrib[name]) > ATTR_MAX:
                el.attrib[name] = el.attrib[name][:ATTR_MAX] + "…"
        el.text, el.tail = _cut(el.text), _cut(el.tail)
    for parent in tree.iter():
        counts: dict[tuple[str, str], int] = {}
        for child in list(parent):
            if not isinstance(child.tag, str):
                continue
            key = (child.tag, child.get("class") or "")
            counts[key] = counts.get(key, 0) + 1
            if counts[key] > SAME_SIBLINGS:
                parent.remove(child)
    return etree.tostring(tree, encoding="unicode", method="html")[:MAX_CHARS]
