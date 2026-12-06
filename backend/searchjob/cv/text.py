"""CV in testo semplice (TXT): stesse sezioni e stesso ordine dell'HTML, per i moduli online che non accettano file."""

from typing import Any


def _block(out: list[str], title: str, lines: list[str]) -> None:
    if lines:
        out.extend(["", title.upper(), *lines])


def render_txt(ctx: dict[str, Any]) -> str:
    t, basics, contacts = ctx["t"], ctx["basics"], ctx["contacts"]
    out: list[str] = [basics.name or "", basics.label or "",
                      " | ".join(x for x in (contacts.email, contacts.phone, basics.location.city) if x)]
    for section in ctx["order"]:
        if section == "summary":
            _block(out, t["summary"], [ctx["summary"]] if ctx["summary"] else [])
        elif section == "skills":
            _block(out, t["competencies"], [", ".join(ctx["competencies"])] if ctx["competencies"] else [])
        elif section == "work":
            lines: list[str] = []
            for w in ctx["work"]:
                head = " - ".join(x for x in (w.get("position"), w.get("name"), w.get("location")) if x)
                lines.append(f"{head} | {w['period']}" if w["period"] else head)
                lines += ([w["summary"]] if w.get("summary") else []) + [f"- {h}" for h in w.get("highlights") or []]
            _block(out, t["experience"], lines)
        elif section == "education":
            _block(out, t["education"], [" - ".join(x for x in (e.get("studyType"), e.get("area"),
                                                                e.get("institution"), e["period"]) if x)
                                         for e in ctx["education"]])
        elif section == "certs":
            _block(out, t["certifications"], [" - ".join(x for x in (c["title"], c["org"], c["year"]) if x)
                                              for c in ctx["certs"]])
        elif section == "languages":
            _block(out, t["languages"], [", ".join(ctx["languages"])] if ctx["languages"] else [])
        elif section in ctx["extra_map"]:
            extra = ctx["extra_map"][section]
            _block(out, extra["title"], [": ".join(x for x in (i["title"], i["text"]) if x) for i in extra["rows"]])
    if ctx.get("privacy"):
        out.extend(["", ctx["privacy"]])
    return "\n".join(out).strip() + "\n"
