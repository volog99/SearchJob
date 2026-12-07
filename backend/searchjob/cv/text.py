"""CV in testo semplice (TXT): stesse sezioni e stesso ordine dell'HTML, per i moduli online che non accettano file."""

from collections.abc import Callable
from typing import Any


def _join(sep: str, *parts: Any) -> str:
    return sep.join(x for x in parts if x)


def _work_lines(ctx: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for w in ctx["work"]:
        head = _join(" - ", w.get("position"), w.get("name"), w.get("location"))
        lines.append(f"{head} | {w['period']}" if w["period"] else head)
        lines += ([w["summary"]] if w.get("summary") else []) + [f"- {h}" for h in w.get("highlights") or []]
    return lines


# sezione -> (chiave del titolo, righe)
_SECTIONS: dict[str, tuple[str, Callable[[dict[str, Any]], list[str]]]] = {
    "summary": ("summary", lambda c: [c["summary"]] if c["summary"] else []),
    "skills": ("competencies", lambda c: [", ".join(c["competencies"])] if c["competencies"] else []),
    "work": ("experience", _work_lines),
    "education": ("education", lambda c: [_join(" - ", e.get("studyType"), e.get("area"), e.get("institution"),
                                                e["period"]) for e in c["education"]]),
    "certs": ("certifications", lambda c: [_join(" - ", x["title"], x["org"], x["year"]) for x in c["certs"]]),
    "languages": ("languages", lambda c: [", ".join(c["languages"])] if c["languages"] else []),
}


def _section(ctx: dict[str, Any], key: str) -> tuple[str, list[str]]:
    if key in _SECTIONS:
        title, lines = _SECTIONS[key]
        return ctx["t"][title], lines(ctx)
    extra = ctx["extra_map"].get(key)
    return (extra["title"], [_join(": ", i["title"], i["text"]) for i in extra["rows"]]) if extra else ("", [])


def render_txt(ctx: dict[str, Any]) -> str:
    basics, contacts = ctx["basics"], ctx["contacts"]
    out: list[str] = [basics.name or "", basics.label or "",
                      _join(" | ", contacts.email, contacts.phone, basics.location.city)]
    for key in ctx["order"]:
        title, lines = _section(ctx, key)
        if lines:
            out.extend(["", title.upper(), *lines])
    if ctx.get("privacy"):
        out.extend(["", ctx["privacy"]])
    return "\n".join(out).strip() + "\n"
