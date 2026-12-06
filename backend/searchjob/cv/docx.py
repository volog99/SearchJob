"""CV in formato DOCX (modificabile in Word), stesse sezioni dell'HTML."""

import io
from typing import Any

from docx import Document
from docx.shared import Pt, RGBColor

BLUE = RGBColor(0x0E, 0x47, 0xA1)


def _heading(doc: Any, text: str) -> None:
    run = doc.add_paragraph().add_run(text.upper())
    run.bold, run.font.size, run.font.color.rgb = True, Pt(11), BLUE


def render_docx(ctx: dict[str, Any], _style: str) -> bytes:  # stesso impianto per i due stili
    t, basics, contacts = ctx["t"], ctx["basics"], ctx["contacts"]
    doc = Document()
    doc.styles["Normal"].font.name = "Arial"
    doc.styles["Normal"].font.size = Pt(10)
    title = doc.add_paragraph().add_run(basics.name or "")
    title.bold, title.font.size, title.font.color.rgb = True, Pt(18), BLUE
    if basics.label:
        doc.add_paragraph(basics.label)
    contact = " · ".join(x for x in (contacts.phone, contacts.email, basics.location.city) if x)
    if contact:
        doc.add_paragraph(contact)
    if ctx.get("summary"):
        _heading(doc, t["summary"])
        doc.add_paragraph(ctx["summary"])
    if ctx["work"]:
        _heading(doc, t["experience"])
        for w in ctx["work"]:
            p = doc.add_paragraph()
            p.add_run(" — ".join(x for x in (w.get("position"), w.get("name")) if x)).bold = True
            if w["period"]:
                p.add_run(f"   {w['period']}")
            if w.get("summary"):
                doc.add_paragraph(w["summary"])
            for h in w.get("highlights") or []:
                doc.add_paragraph(h, style="List Bullet")
    if ctx["education"]:
        _heading(doc, t["education"])
        for e in ctx["education"]:
            head = " — ".join(x for x in (e.get("studyType"), e.get("area")) if x)
            doc.add_paragraph(" · ".join(x for x in (head, e.get("institution"), e["period"]) if x))
    for key, items in (("competencies", ctx["competencies"]), ("languages", ctx["languages"])):
        if items:
            _heading(doc, t[key])
            doc.add_paragraph(", ".join(items))
    if ctx["certs"]:
        _heading(doc, t["certifications"])
        for c in ctx["certs"]:
            doc.add_paragraph(" · ".join(x for x in (c["title"], c["org"], c["year"]) if x), style="List Bullet")
    for extra in ctx.get("extras") or []:
        _heading(doc, extra["title"])
        for i in extra["rows"]:
            doc.add_paragraph(": ".join(x for x in (i["title"], i["text"]) if x), style="List Bullet")
    if ctx.get("privacy"):
        doc.add_paragraph(ctx["privacy"]).runs[0].font.size = Pt(8)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
