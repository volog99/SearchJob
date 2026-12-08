"""Consensi che vanno oltre la candidatura (tappa «Consensi», decisione di Carlo dell'08/12/2026).

Cessione o comunicazione a terzi, partner, clienti e società del gruppo; marketing, pubblicità e comunicazioni
commerciali; newsletter; profilazione; CV tenuto per altre selezioni. Sono le finalità che il GDPR (art. 6-7, 21-22)
e il Garante chiedono di consentire a parte da quella principale. Una casella così non si spunta mai da sola: se è
obbligatoria, o il sito l'ha già spuntata (in un gruppo: un «sì» già scelto, `assents`), l'invio si ferma con
«altro» e decide il capo; se è facoltativa resta vuota.
Il consenso al solo trattamento per la candidatura resta automatico (`fields.consent_choice`).

Scelte, documentate dai test (`tests/applications/test_form_consents.py`):
- una frase dell'informativa che *nega* la cessione («i dati non saranno comunicati a terzi», «we never sell your
  data») non è una richiesta: è il falso positivo tipico delle informative. La negazione copre solo il verbo di
  cessione che segue «non/not/never» e il suo inciso, fino alla virgola o al «e» che apre un'altra frase;
  «tranne», «salvo» ed «except» aprono una frase nuova. Una frase con un verbo di consenso non vale mai come
  negazione, e «non solo» non nega: nel dubbio si ferma;
- nel testo vicino si scarta solo la frase sicuramente informativa («i dati potranno essere comunicati al gruppo»,
  senza parole di consenso); titoli e frasi senza verbo contano. Se la casella da sola non dice a cosa acconsente
  («Consenso *», «I agree»), conta tutto il testo vicino;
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
# i destinatari: l'informativa li elenca, e solo una frase che parla di soli destinatari può essere informativa
_RECIPIENTS = "|".join((
    # terzi, partner, clienti, gruppo
    r"\bterz[ie]\b", r"\bterza parte", r"\bthird[\s-]?part", r"\bpartner", r"\bclient[ie]\b", r"\bclients?\b",
    r"\b(societa|aziende) del gruppo", r"\bgroup compan", r"\baffiliat",
    r"\baltr[ie] (aziend|societ|soggett|enti\b|datori)", r"\bother (compan|organi[sz]ation|employer)",
    r"\b(societa|aziende) (controllate|collegate|consociate)", r"\bsubsidiar",
    r"\bagenzi\w* (per il lavoro|di (ricerca e )?selezione|interinal)", r"\brecruitment agenc",
    r"\b(prospective|potential|potenziali|external|other|future) (employers?|recruiters?|datori)", r"\bemployers\b",
    r"\bvisibil\w* (a|ai|alle|agli|to)\s+(?:\w+\s+){0,2}?(aziend|societ|employer|compan|recruiter|selezionator|datori)",
))
# i fini oltre la candidatura: contano sempre, anche in una frase dell'informativa (salvo negati)
_AIMS = "|".join((
    # cessione e vendita dei dati, o il loro uso per fini propri di chi li riceve
    r"\bcession", r"\bceder", r"\bcedut",
    r"\bautonom\w* finalita", r"\bfinalita autonom", r"\btheir own (purpose|use|marketing)",
    r"\bvend\w*\s+(?:\w+\s+){0,2}?dati", r"\bdati\s+(?:\w+\s+){0,3}?vendut",
    r"\bsell\w*\s+(?:\w+\s+){0,2}?(data|information)", r"\bsold\b",
    # marketing e comunicazioni commerciali
    r"marketing", r"promozional", r"pubblicitar", r"advertis", r"\bpromotional",
    r"\b(comunicazion|finalita|offert|messagg|iniziativ|scop|contatt|e-?mail|informazion)\w*\s+(?:\w+\s+){0,2}?"
    r"commercial",
    r"\b(fin[ie]|us[io]) commercial", r"\battivita commerciali\b",  # «attività commerciale» al singolare è un ruolo
    r"\bcommercial\s+(?:\w+\s+)?(communicat|purpos|offer|messag|e-?mail|contact|information|use)",
    r"ricerch\w* di mercato", r"market research",
    # newsletter e profilazione
    r"newsletter", r"mailing list", r"profilazion", r"\bprofiling", r"\bprofilat",
    # il CV tenuto per altre selezioni: oltre questa candidatura
    r"\b(future|altre|prossime|successive) (selezion|posizion|offert|opportunit|ricerch)", r"talent (pool|community)",
    r"\b(selezion|posizion|offert|opportunit|ricerch)\w*\s+(future|successive|prossime)\b",
    r"\bnuove (offert|opportunit|posizion|selezion)",
    r"\b(future|other) (job|opportunit|vacanc|position|role|recruit|opening)",
))
_AIM = re.compile(_AIMS)
_PURPOSE = re.compile(f"{_RECIPIENTS}|{_AIMS}")
# frasi: punteggiatura, «ma», «tranne» e ogni verbo di consenso aprono una frase nuova
_SPLIT = re.compile(r"[.;:!?\n()\[\]]|\s(?=(?:ma|pero|tuttavia|but|however|tranne|salvo|eccetto|fuorche|"
                    r"ad eccezione|except|unless|other than|apart from)\b)|"
                    r"(?=\b(?:acconsent|consent|autorizz|authori[sz]|accett|accept|agree|desider|iscriv|subscri))")
_CONSENT_VERB = re.compile(r"\b(acconsent|consent|autorizz|authori[sz]|accett|accept|agree|desider|iscriv|subscri)")
_NOT_A_DENIAL = re.compile(r"\bnon (appena|solo|soltanto)\b|\bnot (only|just|merely)\b")
_FILLER = re.compile(r"\b(in (alcun|nessun) (modo|caso)|in any (way|case)|under any circumstances)\b")
_DISCLOSED = (r"\b(comunicat|cedut|condivis|diffus|vendut|trasferit|utilizzat|usat|trattat|impiegat)[ioae]\b|"
              r"\b(shared?|sold|sell|disclosed?|transferred|transfer|passed|pass|given|give|rented|rent|used|use)\b")
# la negazione vale solo per il verbo di cessione che la segue (0-2 parole dopo): «non saranno comunicati»…
_DENIAL = re.compile(rf"(?:\b(?:non|not|never)\b|n't)\s+(?:[\w']+\s+){{0,2}}?(?:{_DISCLOSED})")
# …fino alla virgola o al «e» che apre un'altra frase; «venduti e ceduti», «sell and share» restano nella negazione
_CLAUSE_END = re.compile(rf",|\s(?:e|ed|and)\s+(?!(?:{_DISCLOSED}))")
# una frase dell'informativa (cessione al futuro o possibile) senza parole di consenso non chiede nulla
_INFORMS = re.compile(r"\b(saranno|sara|verranno|verra|potranno|potra|possono|puo|vengono|viene)\s+(?:\w+\s+){0,2}?"
                      r"(comunicat|cedut|condivis|diffus|trasferit|trasmess|inviat|forniti|fornit)|"
                      r"\b(will|may|might|can|could|shall|are|is)\s+(?:\w+\s+){0,2}?(shared|disclosed|transferred|"
                      r"communicated|passed|sent|forwarded|provided|made available)")
_CONSENT_WORD = re.compile(r"consens|acconsent|consent|autorizz|authori[sz]|accett|accept|\bagree|desider|iscriv|"
                           r"subscri|opt.?in")
# una casella che da sola non dice a cosa acconsente («Consenso *», «I agree»): vale lo scopo del testo vicino
_BARE = re.compile(r"(?:[\W_]|\b(?:i|io|do|give|my|il|mio|lo|presto|si|yes|ok|voglio|want|consenso|consent|"
                   r"acconsento|consento|accetto|accept|agree|autorizzo|authori[sz]e|dichiaro|confermo|confirm|"
                   r"obbligatori\w*|facoltativ\w*|required|optional)\b)*")


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFD", text.lower().replace("’", "'"))
    return "".join(c for c in s if not unicodedata.combining(c))


def _claimed(sentence: str) -> str:
    """La frase senza gli incisi negati: «i dati non saranno venduti e saranno comunicati ai partner» → «i dati e
    saranno comunicati ai partner». Una frase con un verbo di consenso non è mai negata; «non solo» non nega."""
    if _CONSENT_VERB.search(sentence):
        return sentence
    text = _NOT_A_DENIAL.sub(" ", _FILLER.sub(" ", sentence))
    while denial := _DENIAL.search(text):
        end = _CLAUSE_END.search(text, denial.end())
        text = text[:denial.start()] + " " + (text[end.start():] if end else "")
    return text


def _informs(sentence: str) -> bool:
    """«I dati potranno essere comunicati a società del gruppo»: l'informativa dice dove vanno i dati, non chiede.
    Solo una frase di soli destinatari: un fine (marketing, newsletter, profilazione…) conta sempre."""
    return (bool(_INFORMS.search(sentence)) and not _CONSENT_WORD.search(sentence)
            and not _AIM.search(_claimed(sentence)))


def _asks(text: str, *, skip_notice: bool = False) -> bool:
    """Una frase di `text` chiede uno scopo oltre la candidatura; `skip_notice` (il testo vicino): si scartano le
    frasi sicuramente informative. Titoli e frasi senza verbo contano sempre: nel dubbio ci si ferma."""
    return any(_PURPOSE.search(_claimed(s)) for s in _SPLIT.split(text)
               if s.strip() and not (skip_notice and _informs(s)))


def beyond_application(kind: str, label: str, options: Sequence[str] = (), near: str = "") -> bool:
    """Il campo chiede un consenso oltre la candidatura? `kind`: il tipo del campo (`FormField.kind`); `near`: il
    testo vicino alla casella sulla pagina (`FormField.near`). Un campo di testo non è mai un consenso."""
    if kind not in CHOICES:
        return False
    own, around, opts = _fold(label), _fold(near), _fold("\n".join(options))
    if kind != "checkbox" and not (_ASSENT.search(f"{own}\n{around}") or _OPTION_ASSENT.search(opts)):
        return False  # una domanda di selezione («Hai esperienza nel marketing?»), non un consenso
    # nel testo vicino si scarta l'informativa, salvo che la casella da sola non dica a cosa: nel dubbio ci si ferma
    return (_asks(own) or _asks(opts)
            or _asks(around, skip_notice=not _BARE.fullmatch(own)))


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
