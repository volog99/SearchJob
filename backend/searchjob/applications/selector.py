# Adattato da ApplyPilot/src/applypilot/scoring/validator.py (BANNED_WORDS, LLM_LEAK_PHRASES, validate_cover_letter),
# commit 4a8d521f, AGPL-3.0 (copia ammessa dal capo il 07/12/2026): elenchi riscritti in italiano, a parole intere.
"""Selezionatore severo (spec dell'invio §4.7): prima un filtro senza token (frasi fatte e frasi che tradiscono
l'AI), poi il ruolo `selezionatore` via `run_role`, che riceve solo testo già filtrato (§6.1). Sotto 7, o con una
debolezza grave (`blocca`), la candidatura non parte da sola. `rewrite` rifà la lettera una volta, in `gate.pre`."""

import logging
import re
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, select

from searchjob.ai.runner import AllModelsFailed, run_role
from searchjob.applications import preview as preview_mod
from searchjob.applications import privacy_note
from searchjob.applications.models import Application
from searchjob.applications.preview import Preview
from searchjob.applications.redact import Known, fold
from searchjob.core.vault import VaultLocked
from searchjob.cv import FidelityError
from searchjob.insights.service import assign, param_for
from searchjob.jobs import posting_for_ai
from searchjob.jobs.models import Job, JobContact, JobPosting
from searchjob.privacy import Data
from searchjob.profiles import Sheet

log = logging.getLogger(__name__)
ROLE = "selezionatore"
MIN_VOTE = 7  # §4.7: sotto 7 blocca sempre

# Frasi fatte (da BANNED_WORDS): radici a inizio parola, così «proattivo/a/i» e «appassionato/a» valgono tutte.
_CLICHES = ("appassionat", "proattiv", "dinamic[oaie]\\b", "mi permetto di", "orientat[oaie] ai risultati",
            "comprovata esperienza", "comprovate capacit", "vasta esperienza", "profonda conoscenza",
            "conoscenza approfondita", "team player", "self.starter", "problem solver", "spirito di iniziativa",
            "sinergi", "valore aggiunto", "soluzioni innovative", "all'avanguardia", "a 360 gradi",
            "fortemente motivat", "altamente motivat", "sono entusiasta", "sono certo che", "sono convinto che",
            "ruolo chiave", "parte integrante", "non vedo l'ora", "mettermi in gioco", "questo dimostra",
            "ci[oò] dimostra")
# Frasi che tradiscono l'AI (da LLM_LEAK_PHRASES), in italiano e in inglese, e segnaposti di un modello rimasti.
_LEAKS = ("mi scuso", "mi dispiace", "come modello", "come intelligenza artificiale", "ecco la lettera",
          "ecco la versione", "ecco una", "ecco il testo", "di seguito (la|il|trovi)", "versione (corretta|rivista|"
          "aggiornata)", "ho riscritto", "ho rimosso", "ho sostituito", "come richiesto", "in base al tuo feedback",
          "secondo le istruzioni", "la lettera seguente", "nota:", "disclaimer", "as an ai", "here is",
          "i apologize", "i am sorry", "\\[(nome|azienda|data|posizione|ruolo|citt)")
_CLICHE_RE = [re.compile(rf"(?<!\w){p}\w*", re.I) for p in _CLICHES]  # la parola intera, per l'istruzione
_LEAK_RE = [re.compile(rf"(?<!\w){p}" if p[0].isalpha() else p, re.I) for p in _LEAKS]


def leaks(text: str) -> list[str]:
    """Frasi che tradiscono l'AI (scuse, «ecco la versione…», segnaposti di un modello rimasti)."""
    return [f"Frase che tradisce l'AI da togliere: «{m.group(0)}»" for r in _LEAK_RE if (m := r.search(text))]


def cliches(text: str) -> list[str]:
    """Le debolezze che si vedono senza AI, come istruzioni per riscrivere (vuoto = nessuna)."""
    return leaks(text) + [f"Frase fatta da togliere: «{m.group(0)}»" for r in _CLICHE_RE if (m := r.search(text))]


@dataclass(frozen=True)
class Judgement:
    vote: int | None  # None: fermata dal filtro senza token, il ruolo non è stato chiamato
    weaknesses: tuple[str, ...]
    blocks: bool

    @property
    def passes(self) -> bool:
        return not self.blocks and self.vote is not None and self.vote >= MIN_VOTE

    def reasons(self) -> tuple[str, ...]:
        """Il motivo per il capo, poi le debolezze (le istruzioni per rifare la lettera sono `reasons()[1:]`)."""
        head = (f"Il Selezionatore ferma l'invio: voto {self.vote}/10" if self.vote is not None
                else "Il Selezionatore ferma l'invio: la lettera ha frasi da togliere")
        return (head, *self.weaknesses)


def by_rules(text: str) -> Judgement | None:
    found = cliches(text)
    return Judgement(None, tuple(found), True) if found else None


def judge(session: Session, profile_id: Any, payload: dict[str, Any]) -> Judgement:
    """Il ruolo, con il dato dichiarato (testo personale: al cloud solo pseudonimizzato). `AllModelsFailed` sale:
    senza giudizio non si invia."""
    out = run_role(ROLE, payload, profile_id=profile_id, session=session, data=Data.PERSONAL_TEXT)
    return Judgement(int(out["voto"]), tuple(str(w) for w in out.get("debolezze") or ()), bool(out["blocca"]))


def _signature_line(line: str, known: Known) -> bool:
    value = fold(line)
    digits = re.sub(r"\D", "", line)
    return bool(value) and (value in known.names or value in known.emails or
                            (len(digits) >= 6 and any(digits.endswith(p) for p in known.phones)))


def split_signature(body: str, known: Known, note_line: str) -> tuple[str, str]:
    """La lettera e la firma in coda (nome, telefono, email del profilo): la firma non va né alla verifica dei
    fatti né all'AI. Profilo vuoto: nessuna firma riconosciuta. La riga dell'informativa del primo contatto (I3)
    sta dopo la firma e resta nella coda."""
    body, note = privacy_note.split_note(body, note_line)
    lines = body.rstrip().split("\n")
    cut = len(lines)
    while cut > 0 and (_signature_line(lines[cut - 1], known) or (not lines[cut - 1].strip() and cut < len(lines))):
        cut -= 1
    if cut == len(lines):
        return body.rstrip(), note
    letter = "\n".join(lines[:cut]).rstrip()
    return letter, body.rstrip()[len(letter):] + note


# Saluto d'apertura (anche con il nome di un referente, email di I3): parola di saluto e una riga che finisce con
# una virgola o con i due punti. «Gentilmente vi chiedo…» non è un saluto.
_GREETING = re.compile(r"^\s*(?:gentil[ei]|egregi[oa]|spett\.?(?:le|abile)|car[oaie]|buongiorno|buonasera|salve|"
                       r"alla cortese attenzione|dear|hello|hi)\b[^\n]{0,80}?[,:]\s*(?:\n|$)", re.I)


def without_greeting(letter: str) -> str:
    """La lettera senza il saluto d'apertura: il nome di una terza persona non va all'AI e non è un fatto da
    cercare nel profilo."""
    return _GREETING.sub("", letter, count=1).lstrip("\n")


def letter_payload(profile: Any, job: Job, letter: str) -> dict[str, Any]:
    """Annuncio ripulito, esperienze e studi senza i dati anagrafici (`basics`), lettera senza firma."""
    sheet = Sheet.model_validate(profile.sheet or {})
    return {"compito": "lettera", "annuncio": posting_for_ai(job.data or {}),
            "profilo": sheet.model_dump(mode="json", exclude_none=True, exclude={"basics"}), "lettera": letter}


def _referent_name(session: Session, job: Job, recipient: str | None) -> str | None:
    """Il nome del referente se l'anteprima va proprio a lui (email di I3), come lo scrive `quick_apply`."""
    from searchjob.applications import (
        channel,  # import ritardato: channel → gate → quick_apply
    )

    rows = list(session.exec(select(JobContact).where(JobContact.job_id == job.id)).all())
    person = channel.referent(rows)
    if person is None or not recipient or (person.person_email or "").lower() != recipient.lower():
        return None
    return " ".join(person.value.split()) or None


def rewrite(session: Session, profile: Any, app: Application, shown: Preview,
            weaknesses: tuple[str, ...]) -> Preview | None:
    """Rifà la lettera una volta con le debolezze come istruzione (§4.7) e salva un'anteprima nuova, con la stessa
    firma; per il modulo anche il PDF della lettera. `None` se non si può rifare: decide il capo. Vale anche per i
    fatti senza la voce della scheda (§6.5): `weaknesses` sono allora le frasi da correggere."""
    from searchjob.applications.letter import cited_of, write_letter

    job = session.get(Job, app.job_id)
    if job is None:
        return None
    posting = JobPosting.model_validate(job.data or {})
    try:
        variant = assign(session, app, only=("lettera",))  # la lettera rifatta resta nella sua variante
        paragraphs = write_letter(session, profile, posting, fixes=list(weaknesses),
                                  variante=param_for(session, variant, "lettera"))
        if shown.channel == "form":
            from searchjob.applications.forms import run as form_run

            form_run.replace_letter(session, profile, app, posting, paragraphs)
    except (FidelityError, AllModelsFailed, VaultLocked, OSError):
        log.warning("Selezionatore: lettera non rifatta", exc_info=True)
        session.rollback()
        return None
    if shown.channel == "email" and (name := _referent_name(session, job, shown.recipient)):
        from searchjob.applications.quick_apply import greet

        paragraphs = greet(paragraphs, name)  # I3: la lettera rifatta resta indirizzata al referente, in locale
    signature = split_signature(shown.body, Known.of(profile), privacy_note.line(session))[1]
    return preview_mod.edit(session, app, shown.subject, "\n\n".join(paragraphs) + signature,
                            cited=cited_of(paragraphs))
