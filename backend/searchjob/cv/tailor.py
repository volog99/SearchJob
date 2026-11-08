"""CV su misura per un annuncio: l'AI può solo riordinare, riassumere e riformulare; i fatti restano quelli della scheda."""

from typing import Any

from sqlmodel import Session

from searchjob.ai.runner import run_role
from searchjob.cv.fidelity import FidelityError, check_fidelity
from searchjob.profiles.sheet import Sheet


def tailor_sheet(session: Session, profile: Any, job_description: str) -> Sheet:
    master = Sheet.model_validate(profile.sheet or {})
    result = run_role("redattore_cv", {"scheda": master.model_dump(mode="json", exclude_none=True),
                                       "annuncio": job_description[:15000]},
                      profile_id=profile.id, session=session)
    data = master.model_dump(mode="json")
    if result.get("label"):
        data["basics"]["label"] = result["label"]
    if result.get("summary"):
        data["basics"]["summary"] = result["summary"]
    order = {name: i for i, name in enumerate(result.get("skills_order") or [])}
    data["skills"] = sorted(data["skills"], key=lambda s: order.get(s.get("name"), len(order)))
    for index, highlights in (result.get("highlights") or {}).items():
        if str(index).isdigit() and int(index) < len(data["work"]):
            data["work"][int(index)]["highlights"] = [str(h) for h in highlights][:6]
    tailored = Sheet.model_validate(data)
    violations = check_fidelity(master, tailored)
    if violations:
        raise FidelityError(violations)
    return tailored
