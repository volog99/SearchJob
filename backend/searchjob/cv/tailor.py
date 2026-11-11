"""CV su misura per un annuncio: l'AI può solo riordinare, riassumere e riformulare; i fatti restano quelli della scheda."""

from dataclasses import asdict, dataclass, field
from typing import Any

from sqlmodel import Session

from searchjob.agent_errors import service as agent_errors
from searchjob.ai.runner import run_role
from searchjob.cv.fidelity import FidelityError, check_fidelity, title_refs
from searchjob.cv.keywords import added_keywords, allowed_keywords, style_report
from searchjob.jobs.clean import clean_text
from searchjob.profiles.sheet import Sheet
from searchjob.settings.service import get_settings


@dataclass
class Tailored:
    sheet: Sheet
    report: dict[str, Any] = field(default_factory=dict)  # parole chiave aggiunte e controllo di stile


def cv_text(sheet: Sheet) -> str:
    """Testo riformulabile del CV (profilo e punti elenco), per il confronto di stile."""
    parts = [sheet.basics.summary or ""] + [h for w in sheet.work for h in w.highlights]
    return "\n".join(p.strip().rstrip(".") + "." for p in parts if p and p.strip())


def tailor_sheet(session: Session, profile: Any, job_description: str) -> Sheet:
    return tailor_cv(session, profile, job_description).sheet


def tailor_cv(session: Session, profile: Any, job_description: str, variante: str | None = None) -> Tailored:
    """`variante` (esperimento «cv_sommario»): «senza» toglie il sommario iniziale, «con» lo tiene."""
    master = Sheet.model_validate(profile.sheet or {})
    cfg = get_settings(session)
    allowed = allowed_keywords(job_description, master, limit=cfg.keyword_cap)
    result = run_role("redattore_cv", {"scheda": master.model_dump(mode="json", exclude_none=True),
                                       "annuncio": clean_text(job_description)[0][:15000], "parole_chiave_ammesse": allowed},
                      profile_id=profile.id, session=session)
    data = master.model_dump(mode="json")
    if result.get("label") and title_refs(master):  # profilo senza titoli: nessun titolo inventato dall'AI
        data["basics"]["label"] = result["label"]
    if result.get("summary"):
        data["basics"]["summary"] = result["summary"]
    order = {name: i for i, name in enumerate(result.get("skills_order") or [])}
    data["skills"] = sorted(data["skills"], key=lambda s: order.get(s.get("name"), len(order)))
    for index, highlights in (result.get("highlights") or {}).items():
        if str(index).isdigit() and int(index) < len(data["work"]):
            data["work"][int(index)]["highlights"] = [str(h) for h in highlights][:6]
    if variante == "senza":
        data["basics"]["summary"] = None
    tailored = Sheet.model_validate(data)
    violations = check_fidelity(master, tailored)
    if violations:
        agent_errors.record(session, "redattore_cv", "cv_non_fedele", "CV adattato: " + agent_errors.describe(violations),
                            profile_id=profile.id)
        raise FidelityError(violations)
    base, new = cv_text(master), cv_text(tailored)
    style = style_report(base, new, max_rewritten=cfg.style_max_rewritten, max_length_delta=cfg.style_max_length_delta)
    return Tailored(tailored, {"parole_chiave": added_keywords(base, new, allowed), "stile": asdict(style)})
