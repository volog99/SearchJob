"""Consensi che vanno oltre la candidatura (tappa «Consensi», decisione di Carlo dell'08/12/2026).

Cessione o comunicazione a terzi, partner, clienti e società del gruppo; marketing, pubblicità e comunicazioni
commerciali; newsletter; profilazione; CV tenuto per altre selezioni. Sono le finalità che il GDPR (art. 6-7, 21-22)
e il Garante chiedono di consentire a parte da quella principale. Una casella così non si spunta mai da sola: se è
obbligatoria, o il sito l'ha già spuntata (in un gruppo: un «sì» già scelto, `assents`), l'invio si ferma con
«altro» e decide il capo; se è facoltativa resta vuota.
Il consenso al solo trattamento per la candidatura resta automatico (`fields.consent_choice`).

Scelte, documentate dai test (`tests/applications/test_form_consents.py`):
- una frase dell'informativa che *nega* la cessione («i dati non saranno comunicati a terzi», «we never sell your
  data») non è una richiesta: è il falso positivo tipico delle informative. Una frase con un verbo di consenso non
  vale mai come negazione, e «non solo» non nega: nel dubbio si ferma;
- una scelta (radio, menu) conta come consenso solo con parole di consenso nella domanda o nelle opzioni («Hai
  esperienza nel marketing?» è una domanda di selezione); una casella di spunta vale sempre come assenso;
- «commerciale» conta solo come fine («comunicazioni commerciali»), non come ruolo («Commerciale Estero»).
Nessun progetto in `third_party/` distingue i consensi (autoply e AIHawk spuntano ogni casella obbligatoria): le
parole sono scritte qui, in italiano e in inglese."""

import re
import unicodedata
from collections.abc import Sequence

CHOICES = frozenset({"checkbox", "radio", "select", "combobox"})
ASKED = ("Il modulo chiede un consenso oltre la candidatura (terzi, partner, marketing, newsletter o profilazione): "
         "«{name}». SearchJob non lo dà mai da solo: decidi tu e completa la candidatura")
PRESET = ("Il modulo ha già spuntato un consenso oltre la candidatura (terzi, partner, marketing, newsletter o "
          "profilazione): «{name}». SearchJob non lo invia mai così da solo: decidi tu e completa la candidatura")

# parole di consenso: una scelta (radio, menu) è un consenso solo con queste, nella domanda o nel testo vicino
_ASSENT = re.compile(r"privacy|gdpr|informativ|consens|acconsent|consent|accett|accept|\bagree|autorizz|authori[sz]|"
                     r"trattament|dati personali|personal data|ricever|receive|iscriv|iscrizion|subscri|opt.?in|"
                     r"desider|would like|wish to|keep me|contattat|be contacted|newsletter|mailing list")
# …o nelle opzioni, senza il «sì» di ogni domanda di selezione
_OPTION_ASSENT = re.compile(r"acconsent|consent|accett|accept|\bagree|autorizz|authori[sz]|desider|iscriv|subscri|"
                            r"opt.?in")
_PURPOSE = re.compile("|".join((
    # terzi, partner, clienti, gruppo
    r"\bterz[ie]\b", r"\bterza parte", r"\bthird[\s-]?part", r"\bpartner", r"\bclient[ie]\b", r"\bclients?\b",
    r"\b(societa|aziende) del gruppo", r"\bgroup compan", r"\baffiliat",
    r"\baltr[ie] (aziend|societ|soggett|enti\b|datori)", r"\bother (compan|organi[sz]ation|employer)",
    # cessione e vendita dei dati
    r"\bcession", r"\bceder", r"\bcedut", r"\bvend\w*\s+(?:\w+\s+){0,2}?dati", r"\bdati\s+(?:\w+\s+){0,3}?vendut",
    r"\bsell\w*\s+(?:\w+\s+){0,2}?(data|information)", r"\bsold\b",
    # marketing e comunicazioni commerciali
    r"marketing", r"promozional", r"pubblicitar", r"advertis", r"\bpromotional",
    r"\b(comunicazion|finalita|offert|messagg|iniziativ|scop|contatt|e-?mail|informazion)\w*\s+(?:\w+\s+){0,2}?"
    r"commercial",
    r"\bcommercial\s+(?:\w+\s+)?(communicat|purpos|offer|messag|e-?mail|contact|information)",
    r"ricerch\w* di mercato", r"market research",
    # newsletter e profilazione
    r"newsletter", r"mailing list", r"profilazion", r"\bprofiling", r"\bprofilat",
    # il CV tenuto per altre selezioni: oltre questa candidatura
    r"\b(future|altre|prossime|successive) (selezion|posizion|offert|opportunit|ricerch)", r"talent (pool|community)",
    r"\b(future|other) (job|opportunit|vacanc|position|role|recruit|opening)",
)))
# frasi: punteggiatura, «ma» e ogni verbo di consenso aprono una frase nuova
_SPLIT = re.compile(r"[.;:!?\n()\[\]]|\s(?=(?:ma|pero|tuttavia|but|however)\b)|"
                    r"(?=\b(?:acconsent|consent|autorizz|authori[sz]|accett|accept|agree|desider|iscriv|subscri))")
_CONSENT_VERB = re.compile(r"\b(acconsent|consent|autorizz|authori[sz]|accett|accept|agree|desider|iscriv|subscri)")
_NOT_A_DENIAL = re.compile(r"\bnon (appena|solo|soltanto)\b|\bnot only\b")
_DENIAL = re.compile(r"\b(non|mai|not|never|nor|ne)\b|n't\b")
_DISCLOSED = re.compile(r"\b(comunicat|cedut|condivis|diffus|vendut|trasferit|utilizzat|usat|trattat|impiegat)[ioae]\b|"
                        r"\b(shared?|sold|sell|disclosed?|transferred|transfer|passed|pass|given|give|rented|rent|"
                        r"used|use)\b")


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFD", text.lower().replace("’", "'"))
    return "".join(c for c in s if not unicodedata.combining(c))


def _denies(sentence: str) -> bool:
    """«I dati non saranno comunicati a terzi»: una frase che nega la cessione, senza verbi di consenso."""
    if _CONSENT_VERB.search(sentence):
        return False
    return bool(_DENIAL.search(_NOT_A_DENIAL.sub(" ", sentence)) and _DISCLOSED.search(sentence))


def _asks(text: str) -> bool:
    return any(_PURPOSE.search(s) for s in _SPLIT.split(text) if s.strip() and not _denies(s))


def beyond_application(kind: str, label: str, options: Sequence[str] = (), near: str = "") -> bool:
    """Il campo chiede un consenso oltre la candidatura? `kind`: il tipo del campo (`FormField.kind`); `near`: il
    testo vicino alla casella sulla pagina (`FormField.near`). Un campo di testo non è mai un consenso."""
    if kind not in CHOICES:
        return False
    head, opts = _fold(f"{label}\n{near}"), _fold("\n".join(options))
    if kind == "checkbox":
        return _asks(head)
    if not (_ASSENT.search(head) or _OPTION_ASSENT.search(opts)):
        return False  # una domanda di selezione («Hai esperienza nel marketing?»), non un consenso
    return _asks(head) or _asks(opts)


_YES = re.compile(r"^(si|yes)\b")
_NO = re.compile(r"\b(non|no|not|nego|rifiut|disagree|decline)\b|n't\b")


def assents(option: str) -> bool:
    """L'opzione già scelta in un gruppo dice sì («Sì», «Acconsento», «I agree»)? «Non acconsento» no."""
    text = _fold(option).strip()
    return bool((_YES.search(text) or _OPTION_ASSENT.search(text)) and not _NO.search(text))


def stop_reason(label: str, *, preset: bool) -> str:
    """Il motivo della fermata per il capo, con l'etichetta accorciata."""
    name = " ".join(label.split())
    name = name if len(name) <= 80 else name[:79].rstrip() + "…"
    return (PRESET if preset else ASKED).format(name=name or "consenso senza etichetta")
