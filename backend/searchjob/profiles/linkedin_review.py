"""Revisione di LinkedIn (spec connettori e carriera §2.4): l'utente incolla titolo, «Informazioni» e competenze; il
Revisore propone versioni per i ruoli cercati. Ogni proposta passa la verifica di fedeltà sul profilo: un testo che
aggiunge fatti si toglie e si spiega perché. Nessun accesso a LinkedIn: l'utente copia a mano."""

import json
import re
import unicodedata
from typing import Any

from pydantic import BaseModel, Field
from sqlmodel import Session

from searchjob.agent_errors import service as agent_errors
from searchjob.ai.runner import run_role
from searchjob.cv import check_fidelity
from searchjob.profiles.preferences import Preferences
from searchjob.profiles.sheet import Sheet

ROLE = "revisore_linkedin"
MAX_ROLES = 3
TITLE_MAX, ABOUT_MAX, MAX_SKILLS = 220, 2600, 15  # limiti di LinkedIn per titolo e «Informazioni»
_NUM = re.compile(r"\d+")
NO_ROLE = ("Scrivi la professione che cerchi nelle Preferenze (mansioni) o il tuo titolo nel profilo: le proposte "
           "sono per quei ruoli.")
NO_FACTS = ("Aggiungi al profilo almeno un'esperienza o una competenza: le proposte usano solo i fatti del profilo, "
            "mai fatti inventati.")


class LinkedInIn(BaseModel):
    titolo: str = Field(default="", max_length=300)
    informazioni: str = Field(default="", max_length=3000)
    competenze: list[str] = Field(default_factory=list, max_length=100)


class LinkedInProposal(BaseModel):
    ruolo: str
    titolo: str = ""
    informazioni: str = ""
    competenze: list[str] = []


class LinkedInReview(BaseModel):
    ruoli: list[str]
    proposte: list[LinkedInProposal]
    tolti: list[str] = []  # cosa è stato tolto perché non risulta dal profilo, e perché


class NothingToReview(ValueError):
    """Profilo senza ruolo o senza fatti: nessuna chiamata all'AI."""


def _fold(text: str) -> str:
    folded = unicodedata.normalize("NFD", text.lower())
    return " ".join("".join(c for c in folded if not unicodedata.combining(c)).split())


def target_roles(profile: Any) -> list[str]:
    """Mansioni cercate (al massimo 3); altrimenti il titolo della scheda o l'ultima posizione."""
    prefs = Preferences.model_validate(profile.preferences or {})
    sheet = Sheet.model_validate(profile.sheet or {})
    wanted = [r.strip() for r in prefs.roles_wanted if r and r.strip()]
    fallback = [t.strip() for t in [sheet.basics.label, *(w.position for w in sheet.work)] if t and t.strip()]
    return list(dict.fromkeys(wanted))[:MAX_ROLES] or fallback[:1]


def _facts(sheet: Sheet) -> tuple[str, set[str]]:
    """Testo della scheda (senza recapiti) e i suoi numeri, uno per uno."""
    text = json.dumps(sheet.model_dump(mode="json", exclude={"basics"}), ensure_ascii=False)
    text += f" {sheet.basics.label or ''} {sheet.basics.summary or ''}"
    return _fold(text), set(_NUM.findall(text))


def _problems(sheet: Sheet, numbers: set[str], text: str) -> list[str]:
    found = [v.detail for v in check_fidelity(sheet, text)]
    if invented := sorted(set(_NUM.findall(text)) - numbers):
        found.append(f"numeri {', '.join(invented)} non presenti nel profilo")
    return found


def _checked(sheet: Sheet, corpus: str, numbers: set[str], item: dict[str, Any],
             tolti: list[str]) -> LinkedInProposal | None:
    ruolo = str(item.get("ruolo") or "").strip()[:120]
    fields: dict[str, str] = {}
    for name, label, limit in (("titolo", "Titolo", TITLE_MAX), ("informazioni", "«Informazioni»", ABOUT_MAX)):
        text = str(item.get(name) or "").strip()[:limit].strip()
        if text and (problems := _problems(sheet, numbers, text)):
            tolti.append(f"{label} per «{ruolo}» tolto: {'; '.join(problems)}")
            text = ""
        fields[name] = text
    skills: list[str] = []
    for raw in item.get("competenze") or []:
        name = str(raw).strip()
        if not name:
            continue
        if _fold(name) in corpus:
            skills.append(name)
        else:
            tolti.append(f"Competenza «{name}» non risulta dal profilo: aggiungila al profilo se è vera")
    proposal = LinkedInProposal(ruolo=ruolo, competenze=list(dict.fromkeys(skills))[:MAX_SKILLS], **fields)
    return proposal if proposal.titolo or proposal.informazioni or proposal.competenze else None


def review(session: Session, profile: Any, body: LinkedInIn) -> LinkedInReview:
    sheet = Sheet.model_validate(profile.sheet or {})
    roles = target_roles(profile)
    if not roles:
        raise NothingToReview(NO_ROLE)
    if not (sheet.work or sheet.skills):
        raise NothingToReview(NO_FACTS)
    out = run_role(ROLE, {"ruoli": roles, "scheda": sheet.model_dump(mode="json", exclude_none=True),
                          "linkedin_attuale": body.model_dump()}, profile_id=profile.id, session=session)
    corpus, numbers = _facts(sheet)
    tolti: list[str] = []
    proposals = [p for item in (out.get("proposte") or [])[:MAX_ROLES] if isinstance(item, dict)
                 if (p := _checked(sheet, corpus, numbers, item, tolti))]
    if tolti:
        agent_errors.record(session, ROLE, "bozza_non_fedele", f"Revisione LinkedIn: {len(tolti)} parti non fedeli",
                            profile_id=profile.id)
    return LinkedInReview(ruoli=roles, proposte=proposals, tolti=tolti)
