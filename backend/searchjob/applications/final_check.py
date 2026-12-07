"""Controlli di `gate.final` sui campi compilati nel modulo (spec dell'invio §6.1), dal più economico:

1. in «Da solo» una risposta trovata per somiglianza o senza provenienza ferma tutto (§4.5);
2. ogni campo preso dal profilo si confronta in locale: diverso → fermata, senza chiamare l'AI;
3. le risposte scritte dalla lettera passano la provenienza dei fatti e il filtro delle frasi dell'AI;
4. il Selezionatore riceve solo i segnaposti dei campi del profilo e il testo libero già filtrato per tipo.
I file non vanno mai all'AI. Qui non si rifà nulla (§4.7): il modulo è già compilato."""

from typing import TYPE_CHECKING, Any

from sqlmodel import Session

from searchjob.ai.runner import AllModelsFailed
from searchjob.applications import preview as preview_mod
from searchjob.applications import redact, selector
from searchjob.applications.letter import letter_ref
from searchjob.applications.models import Application
from searchjob.applications.stops import Block
from searchjob.cv import (
    WHOLE_SHEET,
    AdWords,
    Cited,
    Provenance,
    align,
    facts_beyond,
    provenance,
    sentences,
    unsupported,
)
from searchjob.jobs import posting_for_ai
from searchjob.jobs.models import Job, JobPosting
from searchjob.profiles import Sheet, answer_origin, written_by_user

if TYPE_CHECKING:
    from searchjob.applications.gate import Filled

FREE_SOURCES = ("banca", "alias", "lettera")
LABELS = {"nome": "Nome", "cognome": "Cognome", "nome_completo": "Nome e cognome", "email": "Email",
          "telefono": "Telefono", "citta": "Città", "linkedin": "LinkedIn", "data_nascita": "Data di nascita",
          "indirizzo": "Indirizzo", "cap": "CAP", "codice_fiscale": "Codice fiscale",
          "privacy_consenso": "Consenso privacy"}
AI_DOWN = "Il Selezionatore non ha risposto (AI non disponibile): l'invio aspetta te"


def _label(item: Filled) -> str:
    return LABELS.get(item.canonical, item.canonical.replace("_", " "))


def _few(items: list[str], limit: int = 3) -> str:
    """I primi motivi e «e altri N» (messaggi limitati)."""
    head = "; ".join(items[:limit])
    return head + (f"; e altri {len(items) - limit}" if len(items) > limit else "")


def ad_words(job: Job) -> AdWords:
    """Le parole dell'annuncio per la verifica dei fatti (§6.5): azienda e fonte non sono fatti sul capo; titolo e
    città sono liberi solo nelle frasi senza riferimento («mi candido come…»)."""
    posting = JobPosting.model_validate(job.data or {})
    asks = " ".join(x for x in (job.raw_text, posting.description) if x)
    return AdWords(names=tuple(x for x in (posting.company, job.source) if x),
                   title=" ".join(x for x in (posting.title, posting.location) if x), asks=asks)


def unfaithful(what: str, invented: list[Provenance]) -> list[str]:
    """Fatti senza la voce della scheda (§6.5): il motivo per il capo, poi le frasi da correggere, che `send_due`
    passa una volta al Copywriter."""
    more = f" e altre {len(invented) - 3}" if len(invented) > 3 else ""
    reason = (f"{what} contiene fatti che il profilo non sostiene: "
              + ", ".join(f"«{p.sentence[:80]}»" for p in invented[:3]) + more)
    return [reason, *(f"Nella frase «{p.sentence[:120]}» " + ", ".join(f"«{m}»" for m in p.missing[:4])
                      + " non risulta dalla voce del profilo citata: cita la voce giusta o togli il fatto"
                      for p in invented[:5])]


def _by_the_boss(session: Session, profile: Any, item: Filled) -> bool:
    """Risposta della banca scritta dal capo: è sua, non si verifica come un testo dell'AI. Tutto il resto (lettera,
    risposte nate dalla scheda, alias, origine non nota) passa la provenienza dei fatti e il filtro dell'AI."""
    return item.source in ("banca", "somiglianza") and written_by_user(session, profile.id, item.ref)


def _sheet_ref(session: Session, profile: Any, item: Filled) -> str | None:
    """Le voci della scheda da cui nasce una risposta. Quelle di `seed_from_sheet` (patenti, lingue, titolo,
    disponibilità) uniscono più voci: si verificano su tutta la scheda. Le altre non citano ancora voci (arrivano con
    le risposte aperte del Copywriter, I7): ogni loro fatto è senza origine."""
    from_sheet = item.source in ("banca", "somiglianza") and answer_origin(session, profile.id, item.ref) == "scheda"
    return WHOLE_SHEET if from_sheet else None


def _from_saved_letter(session: Session, app: Application | None, sheet: Sheet, words: AdWords, item: Filled) -> bool:
    """Risposta aperta tratta dalla lettera (I7): si verifica sulla lettera salvata nell'anteprima del modulo, solo se
    è proprio quella da cui nasce (stessa impronta), se ogni fatto della lettera sta nella voce citata e se la
    risposta non aggiunge fatti alla lettera. Ogni altro caso (lettera cambiata, scritta a mano, assente): no."""
    shown = preview_mod.latest(session, app) if app is not None and item.source == "lettera" else None
    if shown is None or shown.channel != "form" or not shown.cited or not shown.body.strip():
        return False
    paragraphs = shown.body.split("\n\n")
    if item.ref != letter_ref(paragraphs):
        return False
    body = selector.without_greeting(shown.body)
    if unsupported(provenance(sheet, align(body, shown.cited), words)):
        return False
    return not facts_beyond(sheet, item.text, "\n".join(paragraphs))


def check(session: Session, profile: Any, job: Job, filled: list[Filled], *, auto: bool,
          app: Application | None = None) -> Block | None:
    """Perché non cliccare (`None` = si clicca). `auto`: «Da solo»; il clic del capo accetta la somiglianza come
    testo libero (§6.1). `app`: la candidatura, per la lettera salvata da cui nascono le risposte aperte."""
    fields = [f for f in filled if not f.file]
    if auto and (loose := [f for f in fields if f.source == "somiglianza" or not f.ref]):
        return Block("domanda_senza_risposta", "Risposta senza provenienza esatta (" +
                     ", ".join(_label(f) for f in loose[:3]) + "): «Da solo» non la usa, conferma tu")
    known = redact.Known.of(profile)
    tokens: list[str] = []
    for f in (f for f in fields if f.source == "profilo"):
        token = redact.placeholder(f.canonical, f.text, known)
        if redact.differs(token):
            return Block("fedelta", f"Il campo «{_label(f)}» del modulo non corrisponde al profilo: controlla "
                                    "prima di inviare")
        tokens.append(token)
    free = [f for f in fields if f.source != "profilo"]  # banca, alias, lettera; somiglianza solo nel clic manuale
    sheet, words = Sheet.model_validate(profile.sheet or {}), ad_words(job)
    for f in (f for f in free if not _by_the_boss(session, profile, f)):
        if leaks := selector.leaks(f.text):
            return Block("selezionatore", f"Risposta «{_label(f)}» da rivedere: " + _few(leaks))
        # una risposta tratta dalla lettera verificata ha i fatti della lettera: si cercano in tutta la scheda
        ref = WHOLE_SHEET if _from_saved_letter(session, app, sheet, words, f) else _sheet_ref(session, profile, f)
        if invented := unsupported(provenance(sheet, [Cited(s, ref) for s in sentences(f.text)], words)):
            return Block("fedelta", unfaithful(f"La risposta «{_label(f)}»", invented)[0])
    if not free:
        return None  # solo campi del profilo, già confrontati: niente da far leggere all'AI
    payload = {"compito": "risposte", "annuncio": posting_for_ai(job.data or {}),
               "risposte": [{"campo": redact.redact(f.label, known) if f.label else _label(f),
                             "testo": redact.redact(f.text, known)} for f in free],
               "dati_del_profilo": tokens}
    try:
        verdict = selector.judge(session, profile.id, payload)
    except AllModelsFailed:
        return Block("ai_non_disponibile", AI_DOWN)
    if verdict.passes:
        return None
    return Block("selezionatore", f"Il Selezionatore ferma l'invio (voto {verdict.vote}/10): " +
                 (_few(list(verdict.weaknesses)) or "candidatura debole"))
