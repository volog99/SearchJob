"""CV in formato DOCX (modificabile in Word), stesse sezioni dell'HTML."""

import io
from typing import Any

from docx import Document
from docx.shared import Pt, RGBColor

BLUE = RGBColor(0x0E, 0x47, 0xA1)


def _join(sep: str, *parts: Any) -> str:
    return sep.join(x for x in parts if x)


def _heading(doc: Any, text: str) -> None:
    run = doc.add_paragraph().add_run(text.upper())
    run.bold, run.font.size, run.font.color.rgb = True, Pt(11), BLUE


def _section(doc: Any, title: str, lines: list[str], style: str | None = None) -> None:
    """Titolo e una riga per voce; niente se non ci sono voci."""
    if lines:
        _heading(doc, title)
        for line in lines:
            doc.add_paragraph(line, style=style)


def _header(doc: Any, ctx: dict[str, Any]) -> None:
    basics, contacts = ctx["basics"], ctx["contacts"]
    title = doc.add_paragraph().add_run(basics.name or "")
    title.bold, title.font.size, title.font.color.rgb = True, Pt(18), BLUE
    for line in (basics.label, _join(" · ", contacts.phone, contacts.email, basics.location.city)):
        if line:
            doc.add_paragraph(line)


def _work(doc: Any, ctx: dict[str, Any]) -> None:
    if ctx["work"]:
        _heading(doc, ctx["t"]["experience"])
    for w in ctx["work"]:
        p = doc.add_paragraph()
        p.add_run(_join(" — ", w.get("position"), w.get("name"))).bold = True
        if w["period"]:
            p.add_run(f"   {w['period']}")
        if w.get("summary"):
            doc.add_paragraph(w["summary"])
        for h in w.get("highlights") or []:
            doc.add_paragraph(h, style="List Bullet")


def render_docx(ctx: dict[str, Any], _style: str) -> bytes:  # stesso impianto per i due stili
    t = ctx["t"]
    doc = Document()
    doc.styles["Normal"].font.name = "Arial"
    doc.styles["Normal"].font.size = Pt(10)
    _header(doc, ctx)
    _section(doc, t["summary"], [ctx["summary"]] if ctx.get("summary") else [])
    _work(doc, ctx)
    _section(doc, t["education"], [_join(" · ", _join(" — ", e.get("studyType"), e.get("area")),
                                         e.get("institution"), e["period"]) for e in ctx["education"]])
    for key in ("competencies", "languages"):
        _section(doc, t[key], [", ".join(ctx[key])] if ctx[key] else [])
    _section(doc, t["certifications"], [_join(" · ", c["title"], c["org"], c["year"]) for c in ctx["certs"]],
             "List Bullet")
    for extra in ctx.get("extras") or []:
        _section(doc, extra["title"], [_join(": ", i["title"], i["text"]) for i in extra["rows"]], "List Bullet")
    if ctx.get("privacy"):
        doc.add_paragraph(ctx["privacy"]).runs[0].font.size = Pt(8)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
