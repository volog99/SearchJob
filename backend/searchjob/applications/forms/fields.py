# Adattato da autoply/src/core/form-filler/field-classifier.ts (FIELD_PATTERNS, HUMAN_ONLY_PATTERNS,
# SENSITIVE_QUESTION_PATTERNS, isIdentityField), tradotto e ampliato per i form italiani
"""Classificazione dei campi e piano di compilazione dalla scheda: deterministico, l'AI solo per le domande aperte."""

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from sqlmodel import Session

from searchjob.profiles import Resolved, Sheet, split_name
from searchjob.profiles.answers import AnswerSource, find_answer, normalize_question
from searchjob.profiles.contacts import effective_contacts

# L'ordine conta: prima ciò che non va mai compilato in automatico
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [(kind, re.compile(rx, re.I)) for kind, rx in [
    ("identita", r"carta d.?identit|passaport|passport|documento d.?identit|identity (card|document)|patente.*(fronte|retro|scansione|copia)"),
    ("sensibile", r"categori\w* protett|68/99|invalidit|disabilit|disabled|stato civile|marital|\bfigli\b|children|"
                  r"\bsesso\b|gender|\bsex\b|etni|ethnic|\brace\b|religion|salute|health|gravidanz|pregnan|"
                  r"orientamento|sexual|veteran|militare|pronoun|data di nascita|date of birth|\bdob\b|"
                  r"codice fiscale|tax code|\bcap\b|zip|postal code|indirizzo(?! ?(e-?mail|di posta))|street address|"
                  r"nazionalit|citizenship"),
    ("sconosciuta", r"codice di verifica|verification code|\botp\b|one.time password|captcha"),
    ("cv", r"\bcv\b|curricul|resume|résumé"),
    ("lettera", r"lettera di presentazione|lettera motivazionale|cover.?letter|covering letter|motivation letter"),
    ("privacy_consenso", r"privacy|trattamento dei dati|gdpr|informativa|consenso|i agree|accetto|consent"),
    ("linkedin", r"linkedin"),
    ("email", r"e-?mail"),
    ("telefono", r"telefon|cellular|phone|mobile|\btel\b"),
    ("nome_completo", r"nome e cognome|cognome e nome|nome completo|full.?name|your name"),
    ("cognome", r"cognome|last.?name|surname|family.?name"),
    ("nome", r"^\s*(il tuo )?nome\b(?!.*(azienda|societ|referente))|first.?name|given.?name"),
    ("citta", r"citt|comune|city|location|residen"),
    ("disponibilita", r"disponibilit|data di inizio|start date|preavviso|notice|quando puoi iniziare"),
    ("ral_attuale", r"(\bral\b|retribuzion|stipendi|salar|salary|compensation)[^?]{0,25}(attual|corrent|precedent|"
                    r"ultim|current|percepit|odiern|history|present)|(attual|corrent|precedent|ultim|current|"
                    r"previous|last|past|present|odiern)\w*[^?]{0,25}(\bral\b|retribuzion|stipendi|salary)"),
    ("ral", r"\bral\b|retribuzion|stipendi|salary|compensation"),
    ("patente", r"patente|driving licen|driver.s licen"),
]]
KINDS: tuple[str, ...] = tuple(kind for kind, _ in _PATTERNS)  # nomi canonici dei campi (anche per il mappatore)
_CONSENT_YES = re.compile(r"^(si|yes)\b|accett|acconsent|consento|i agree|\bagree\b")
_CONSENT_NO = re.compile(r"\bnon\b|\bno\b|\bnot\b|nego|rifiut|disagree")
_OPEN = re.compile(r"perch[eé]|why|descriv|describe|raccont|tell us|motivazion|presentati|cosa ti", re.I)
_ANSWERED = ("disponibilita", "ral", "patente", "aperta")


@dataclass
class FormField:
    ref: str
    role: str
    label: str
    required: bool = False
    options: list[str] = field(default_factory=list)
    kind: str = "text"  # text | email | tel | select | radio | checkbox | file | textarea
    prefilled: bool = False  # già scritto (dall'ATS, dal CV caricato, da un giro prima) o file già caricato


@dataclass
class FillPlan:
    values: dict[str, str] = field(default_factory=dict)
    files: dict[str, str] = field(default_factory=dict)  # ref → "cv" | "lettera"
    human: list[str] = field(default_factory=list)  # campi obbligatori che SearchJob non sa compilare
    sensitive: list[str] = field(default_factory=list)  # mai compilati in automatico
    open: list[FormField] = field(default_factory=list)  # domande aperte senza risposta in banca
    # ref → (nome canonico, provenienza, prova) di ogni valore: diventa `gate.Filled` per `before_submit` (§6.1)
    origins: dict[str, tuple[str, AnswerSource, str]] = field(default_factory=dict)


def classify(f: FormField) -> str:
    label = (f.label or "").strip()
    for kind, pattern in _PATTERNS:
        if pattern.search(label):
            return kind
    if f.kind == "email":
        return "email"
    if f.kind == "tel":
        return "telefono"
    if f.kind == "textarea" or _OPEN.search(label):
        return "aperta"
    return "sconosciuta"


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in s if not unicodedata.combining(c)).strip()


_CHECK_YES = {"si", "yes", "true", "1"}
_CHECK_NO = {"no", "false", "0"}


def checkbox_state(value: str | None) -> bool | None:
    """Casella di spunta: True spuntata, False no, None se la risposta non è chiara (decide l'utente)."""
    folded = _fold(value or "").strip()
    return True if folded in _CHECK_YES else False if folded in _CHECK_NO else None


def _pick(options: list[str], value: str) -> str | None:
    """Valore di un menu o di una scelta: l'opzione che corrisponde alla risposta, altrimenti None."""
    if not options:
        return value
    wanted, options = _fold(value), [o for o in options if _fold(o)]  # l'opzione vuota non è una risposta
    exact = [o for o in options if _fold(o) == wanted]
    if exact or not wanted:
        return exact[0] if exact else None

    def words(small: str, big: str) -> bool:  # parole intere: «no» non è dentro «non»
        return re.search(rf"(?<!\w){re.escape(small)}(?!\w)", big) is not None
    partial = [o for o in options if words(wanted, _fold(o)) or words(_fold(o), wanted)]
    return partial[0] if len(partial) == 1 else None  # più candidate: non si indovina


def _profile_values(profile: Any) -> dict[str, str | None]:
    sheet = Sheet.model_validate(profile.sheet or {})
    first, last = split_name(sheet.basics.name or profile.name)
    contacts = effective_contacts(profile)
    url = sheet.basics.url or ""
    full = " ".join(x for x in (first, last) if x) or None
    return {"nome": first, "cognome": last, "nome_completo": full, "email": contacts.email, "telefono": contacts.phone,
            "citta": sheet.basics.location.city, "linkedin": url if "linkedin" in url.lower() else None}


def profile_answers(profile: Any) -> dict[str, Resolved]:
    """I dati del profilo per la riesecuzione (`forms/replay.py`), con la provenienza; solo quelli presenti."""
    return {key: Resolved(text=value, source="profilo", ref=f"profilo.{key}")
            for key, value in _profile_values(profile).items() if value}


_PREVIEW_LABELS = (("nome", "Nome"), ("cognome", "Cognome"), ("email", "Email"), ("telefono", "Telefono"),
                   ("citta", "Città"), ("linkedin", "LinkedIn"))


def preview_values(profile: Any) -> list[tuple[str, str]]:
    """I dati del profilo con cui si compilano i campi del modulo, per l'anteprima (C0d); solo quelli presenti."""
    known = _profile_values(profile)
    return [(label, value) for key, label in _PREVIEW_LABELS if (value := known.get(key))]


def plan_fill(session: Session, profile: Any, fields: list[FormField]) -> FillPlan:
    plan, known = FillPlan(), _profile_values(profile)
    for f in fields:
        kind = classify(f)
        if kind in ("sensibile", "identita"):
            plan.sensitive.append(f.label)
            continue
        if kind in ("cv", "lettera") and f.kind == "file":
            if not f.prefilled:  # un file già caricato non si ricarica a ogni giro
                plan.files[f.ref] = kind
            continue
        if kind == "privacy_consenso":
            if f.required and f.kind in ("radio", "select"):  # consenso a scelta: l'opzione «sì», mai indovinata
                yes = [o for o in f.options if _CONSENT_YES.search(_fold(o)) and not _CONSENT_NO.search(_fold(o))]
                if len(yes) == 1:
                    plan.values[f.ref] = yes[0]
                else:
                    plan.human.append(f.label)
            elif f.required:
                plan.values[f.ref] = "true"
            if f.ref in plan.values:  # regola fissa, non un dato: solo i consensi obbligatori, sempre «sì»
                plan.origins[f.ref] = (kind, "profilo", "consenso")
            continue
        if kind == "ral_attuale":  # D.Lgs. 96/2026: non si chiede e non si compila mai
            from searchjob.agent_errors import service as agent_errors

            agent_errors.record(session, None, "domanda_vietata", "Campo del modulo sulla RAL attuale",
                                profile_id=profile.id)
            plan.human.append(f"{f.label} (richiesta non consentita dal D.Lgs. 96/2026: indica la RAL desiderata)")
            continue
        value: str | None = known.get(kind)
        origin: tuple[str, AnswerSource, str] = (kind, "profilo", f"profilo.{kind}")
        if kind in _ANSWERED or (kind == "lettera" and f.kind != "file"):
            answer = find_answer(session, profile.id, f.label)
            value = answer.answer if answer and answer.answer else None
        if value is None and f.prefilled:
            continue  # scritto dall'ATS o preso dal CV e nessun valore nostro: resta com'è, senza domande
        if kind in _ANSWERED or (kind == "lettera" and f.kind != "file"):
            if value is None and kind in ("aperta", "lettera"):
                plan.open.append(f)
                continue
            exact = answer is not None and answer.question_norm == normalize_question(f.label)
            # la somiglianza cita la risposta usata (da dove viene), ma non vale mai da sola in «Da solo»
            origin = (kind, "banca" if exact else "somiglianza", str(answer.id)) if answer else origin
        if f.kind == "checkbox" and value is not None and checkbox_state(value) is None:
            plan.human.append(f.label)  # risposta non chiara per una casella: decide l'utente
        elif value is not None and (picked := _pick(f.options, value)) is not None:
            plan.values[f.ref] = picked
            plan.origins[f.ref] = origin
        elif f.required:
            plan.human.append(f.label)
    return plan
