# Modello di riferimento: career-ops/lib/privacy-guard.mjs (valori protetti + pattern)
"""Riconoscitori deterministici di dati personali italiani più i valori noti del profilo."""

import re
import unicodedata
from dataclasses import dataclass

_CF_RE = re.compile(
    r"\b[A-Z]{6}[0-9LMNPQRSTUV]{2}[A-EHLMPR-T][0-9LMNPQRSTUV]{2}[A-Z][0-9LMNPQRSTUV]{3}[A-Z]\b", re.I)
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,32}", re.I)
_IBAN_LEN = {"IT": 27, "SM": 27, "FR": 27, "DE": 22, "ES": 24, "GB": 22, "CH": 21, "AT": 20, "BE": 16, "NL": 18}
# Fissi e cellulari, con o senza +39/0039; poi 39 senza «+» solo davanti a un cellulare 3xx di 9-10 cifre
# (`393331234567`, `wa.me/39…`, errore 523). Mai dentro un numero più lungo (`1.350.000.000`)
_PHONE_RE = re.compile(r"(?<![\w+])(?<!\d[.,])(?:(?:(?:\+39|0039) ?)?(?:3\d{2}|0\d{1,3})(?:[ .-]?\d){5,8}"
                       r"|39[ .-]?3[1-9]\d(?:[ .-]?\d){6,7})\b")
# Hanno la forma di un telefono ma non lo sono: date gg.mm.aaaa, importi in migliaia con la valuta accanto
_DATE_RE = re.compile(r"(?:0[1-9]|[12]\d|3[01])([.-]?)(?:0[1-9]|1[0-2])\1(?:19|20)\d{2}")
# La stessa data intera nel testo, non dentro un numero più lungo: un telefono non comincia lì dentro (due date
# affiancate di una carta, «01.02.2021 12.03.2032», non diventano «<TEL_1>.03.2032»)
_DATE_IN_TEXT_RE = re.compile(rf"(?<![\w+])(?<!\d[.,/-]){_DATE_RE.pattern}(?!\w)(?![.,/-]\d)")
_THOUSANDS_RE = re.compile(r"\d{1,3}(?:\.\d{3})+")
_CURRENCY_AFTER_RE = re.compile(r"(?:,\d{1,2})?\s*(?:di\s+)?(?:€|euro\b|eur\b)", re.I)
_CURRENCY_BEFORE_RE = re.compile(r"(?:€|\beuro|\beur)\s*$", re.I)
# Gli identificatori (UUID 8-4-4-4-12) non sono dati personali: le loro cifre non sono telefoni né altro
_UUID_RE = re.compile(r"(?<![\w-])[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?![\w-])", re.I)
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
_DOC_RES = [re.compile(p) for p in (
    r"\b[A-Z]{2}\d{5}[A-Z]{2}\b",       # carta d'identità elettronica
    r"\b[A-Z]{2}\d{7}[A-Z]?\b",         # passaporto / patente
    r"\bU1[A-Z0-9]{7}[A-Z]\b",          # patente (formato U1)
)]
_MONTHS = "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre"
_BIRTH_RE = re.compile(
    rf"(?:\bnat[oa]\b[^\n]{{0,40}}?\bil|\bdata di nascita:?)\s*(\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}|\d{{1,2}}\s+(?:{_MONTHS})\s+\d{{4}})", re.I)
_NAME_WORD = r"[A-ZÀ-Ý][A-Za-zÀ-ÿ'’]+"
_LABELLED_NAME_RE = re.compile(
    rf"(?:\b(?:sottoscritt[oa]|intestat[oa] a|assicurat[oa]|partecipante|mi chiamo|sig\.(?:ra)?|nome e cognome|cognome e nome|nominativo)\s*:?\s+)"
    rf"({_NAME_WORD}(?:\s+{_NAME_WORD}){{1,3}})", re.I)
# Un solo valore dopo «Cognome:», «Nome:», «Luogo di nascita:» (attestati, moduli): servono i due punti, così
# «il nome dell'azienda» resta; valore sulla stessa riga e con l'iniziale maiuscola (difetto 1 della prova P5)
_LABELLED_FIELD_RE = re.compile(
    rf"(?<![\w'’])(?i:(cognome|nome|luogo di nascita))[ \t]*:[ \t]*"
    rf"({_NAME_WORD}(?:[ \t]+(?!(?i:cognome|nome|luogo di nascita)[ \t]*:){_NAME_WORD}){{0,2}})")  # non l'etichetta dopo
_FIELD_KIND = {"cognome": "NOME", "nome": "NOME", "luogo di nascita": "LUOGO"}
_COMPANY_WORDS = {"SRL", "SPA", "SNC", "SAS", "SRLS", "S.R.L", "S.P.A", "COOP", "GROUP", "ITALIA"}
_HEADING_WORDS = {"CURRICULUM", "VITAE", "EUROPASS", "INFORMAZIONI", "PERSONALI", "CV", "PROFILO", "ESPERIENZE"}
# Intestazioni dei documenti d'identità (errore 2 di difetti-p5-d1): possono essere cognomi («Giulia Carta»), quindi
# la riga non è un nome solo se è fatta tutta di queste parole («REPUBBLICA ITALIANA», «EMISSIONE SCADENZA»)
_DOC_HEADING_WORDS = {"REPUBBLICA", "ITALIANA", "MINISTERO", "CARTA", "PATENTE", "PASSAPORTO", "EMISSIONE", "SCADENZA"}
_ADDRESS_RE = re.compile(
    r"\b(?:via|viale|piazza|piazzale|corso|vicolo|largo|strada|contrada|localit[aà])\s+"
    r"[A-ZÀ-Ý][\w'’ .]{1,40}?\s\d{1,4}[a-zA-Z]?\b", re.I)
# Matricola solo con l'etichetta («matricola:», «n. matricola», «numero di matricola») e un codice con almeno una
# cifra: «la matricola aziendale» resta (spec invio automatico avanzato §6.1, tappa I0)
_MATRICOLA_RE = re.compile(
    r"(?<![\w'’])(?:(?:n(?:r|um)?\.?|n[°º]|numero)\s*(?:di\s+)?)?matricola\s*(?:n(?:r|um)?\.?|n[°º]|numero)?\s*[:.#]?\s*"
    r"(?=[A-Z/-]*\d)([A-Z0-9][A-Z0-9/-]{2,19})(?![\w/-])", re.I)
# Numero d'iscrizione a un albo o ordine, con l'etichetta (la scheda non ha un campo albo: sta nel testo libero).
# «Ordine di acquisto n. …» e «ordine del giorno n. …» restano: l'ordine conta solo «degli/dei/delle/professionale»
_CODE = r"\s*[:.#]?\s*(?=[A-Z/-]*\d)([A-Z0-9][A-Z0-9/-]{1,19})(?![\w/-])"
_NUMBER_MARK = r"(?<![\w'’])(?:n(?:r|um)?\.?|n[°º]|numero)"
_REGISTER_RES = [re.compile(p, re.I) for p in (
    rf"(?<![\w'’])(?:alb[oi]|ordine\s+(?:degli|dei|delle|professionale)|iscrizione|iscritt[oa])\b[^\n;]{{0,80}}?"
    rf"{_NUMBER_MARK}{_CODE}",
    rf"{_NUMBER_MARK}\s*(?:di\s+)?iscrizione\b[^\n;:]{{0,40}}?{_CODE}",
)]
# Profili personali per forma (la scheda ha solo `basics.url`): LinkedIn /in/ e /pub/, GitHub, GitLab e social. Le
# pagine delle aziende e degli annunci («linkedin.com/company/…», «/jobs/view/…») sono pubbliche e restano
_PROFILE_URL_RE = re.compile(
    r"(?<![\w.@/-])(?:https?://)?(?:www\.|[a-z]{2}\.)?(?:linkedin\.com/(?:in|pub)/"
    r"|(?:github|gitlab|instagram|facebook|twitter|x|tiktok|dribbble)\.com/(?!(?:company|jobs|about|features|login|"
    r"explore|pages|orgs|topics|search)\b)|behance\.net/|medium\.com/@)[\w%-]+(?:[./][\w%-]+)*/?", re.I)
# Il valore è la prima parola e fino a 3 parole dopo (paesi in più parole, doppia cittadinanza): dopo «/» e «,» una
# parola qualsiasi; dopo uno spazio o «e» ogni parola tranne quelle che aprono il resto della frase («italiana e
# residenza a…», «con permesso…», «disponibile da subito»). Nel dubbio si maschera (I0 rifiniture)
_NAT_WORD = r"[A-Za-zÀ-ÿ'’]+(?![\w'’])"
_NOT_NATIONALITY = (r"(?i:e|ed|o|con|senza|per|ma|che|non|in|a|da|dal|dalla|su|tra|fra|residenza|residente|domicilio"
                    r"|domiciliat[oa]|permesso|soggiorno|carta|patente|disponibile|disponibilit[aà]|automunit[oa]"
                    r"|nat[oa]|regolare|madrelingua|lingua|lingue|stato|celibe|nubile|coniugat[oa]|et[aà]|anni"
                    r"|telefono|email|indirizzo|via)(?![\w'’])")
_CITIZENSHIP_RE = re.compile(
    rf"(?<![\w'’])(?i:cittadinanza|nazionalit[aà])[ \t]*:[ \t]*({_NAT_WORD}(?:[ \t]*[/,][ \t]*{_NAT_WORD}"
    rf"|(?:[ \t]+ed?)?[ \t]+(?!{_NOT_NATIONALITY}){_NAT_WORD}){{0,3}})")
# Il tipo del segnaposto da una parte del nome della chiave: «telefono_cand», «0_email», «nascita_iso»
_KNOWN_KIND = {"nome": "NOME", "cognome": "NOME", "indirizzo": "INDIRIZZO", "email": "EMAIL", "telefono": "TEL",
               "nascita": "NASCITA", "url": "URL", "citta": "LUOGO", "provincia": "LUOGO", "cap": "CAP",
               "albo": "ALBO"}  # T9: `albo_numero_0`, `albo_provincia_0` (nome dell'albo con la provincia)
# Un luogo che è anche una parola («Grado», «Fondi», «Marche») vale solo con l'iniziale maiuscola o tutto in
# maiuscolo; una sigla o un comune corto («MI», «Ne») solo scritto così o in maiuscolo («mi chiamo» resta)
_PLACE_KINDS = {"LUOGO"}
# Scritto in minuscolo il luogo si maschera lo stesso («vivo a milano»), salvo i comuni e le regioni che sono anche
# parole comuni: quelli solo dopo «a», «ad», «presso», «provincia/comune/città di» (nel dubbio si maschera, I0 rifiniture)
_COMMON_WORD_PLACES = frozenset((
    "grado arco fondi massa marche prato lodi noto vasto fermo latina potenza spezia aquila sale riva cento monte "
    "ponte arena sesto calcio mira dolo mori chiusi bosco gallo torre sala rosa lama porto campo brindisi mola cave "
    "celle pieve scala vico borgo castello paese villa isola rocca toscana veneto trentino lago piano valle nave "
    "pesche vita mele ceto lana bagno pietra").split())
_PLACE_MARKER_RE = re.compile(r"(?:(?<![\w'])(?:a|ad|presso)|\b(?:provincia|comune|citta) di)\s+$")

_CF_ODD = dict(zip("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                   [1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 2, 4, 18, 20, 11, 3,
                    6, 8, 12, 14, 16, 10, 22, 25, 24, 23], strict=True))
_CF_EVEN = {**{str(i): i for i in range(10)}, **{c: i for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ")}}


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    kind: str


def cf_valid(cf: str) -> bool:
    cf = cf.upper()
    total = sum(_CF_ODD[c] if i % 2 == 0 else _CF_EVEN[c] for i, c in enumerate(cf[:15]))
    return chr(65 + total % 26) == cf[15]


def _iban_valid(compact: str) -> bool:
    rearranged = compact[4:] + compact[:4]
    return int("".join(str(int(c, 36)) for c in rearranged)) % 97 == 1


def _iban_spans(text: str) -> list[Span]:
    spans = []
    for m in _IBAN_RE.finditer(text):
        raw = m.group(0)
        lengths = [_IBAN_LEN[raw[:2].upper()]] if raw[:2].upper() in _IBAN_LEN else range(34, 14, -1)
        for n in lengths:
            count, end = 0, 0
            for i, ch in enumerate(raw):
                if ch != " ":
                    count += 1
                if count == n:
                    end = i + 1
                    break
            if end and _iban_valid(raw[:end].replace(" ", "").upper()):
                spans.append(Span(m.start(), m.start() + end, "IBAN"))
                break
    return spans


def _piva_valid(digits: str) -> bool:
    """Cifra di controllo della partita IVA (11 cifre, algoritmo di Luhn)."""
    total = sum(int(c) if i % 2 == 0 else (2 * int(c) - 9 if int(c) > 4 else 2 * int(c))
                for i, c in enumerate(digits[:10]))
    return (10 - total % 10) % 10 == int(digits[10])


def _not_a_phone(text: str, m: re.Match[str]) -> bool:
    """Date, partite IVA e importi con la forma di un telefono (guardia dell'errore 523)."""
    raw = m.group(0)
    if _DATE_RE.fullmatch(raw):
        return True
    # i cellulari (3xx) non hanno 11 cifre, salvo 39 + uno di 9 (393…); un fisso di 11 cifre attaccate passa il
    # controllo 1 volta su 10
    if len(raw) == 11 and raw.isdigit() and not raw.startswith("393") and _piva_valid(raw):
        return True
    return bool(_THOUSANDS_RE.fullmatch(raw)) and bool(
        _CURRENCY_AFTER_RE.match(text, m.end()) or _CURRENCY_BEFORE_RE.search(text, 0, m.start()))


def _phone_spans(text: str) -> list[Span]:
    """Telefoni; uno che comincerebbe dentro una data si cerca di nuovo dalla fine della data, così il numero
    vero subito dopo («01.02.2021 02 12345678») resta mascherato (errore 2 di difetti-p5-d1)."""
    dates = [m.span() for m in _DATE_IN_TEXT_RE.finditer(text)]
    spans: list[Span] = []
    pos = 0
    while m := _PHONE_RE.search(text, pos):
        date_end = next((b for a, b in dates if a <= m.start() < b), None)
        if date_end is not None:
            pos = date_end
            continue
        if not _not_a_phone(text, m):
            spans.append(Span(m.start(), m.end(), "TEL"))
        pos = m.end()
    return spans


def fold(text: str) -> str:
    """Minuscole senza accenti, apostrofi tipografici normalizzati; stessa lunghezza del testo."""
    return "".join(unicodedata.normalize("NFD", c)[0].lower() if c not in "’‘`´" else "'" for c in text)


def _kind_of(key: str) -> str:
    return next((_KNOWN_KIND[p] for p in key.split("_") if p in _KNOWN_KIND), "NOME")


def _known_spans(text: str, known: dict[str, str]) -> list[Span]:
    folded, spans = fold(text), []
    for key, value in known.items():
        value = (value or "").strip()
        if len(value) < 2:
            continue
        kind = _kind_of(key)
        if kind in _PLACE_KINDS and len(value) <= 3:  # falso positivo: «mi» di «mi chiamo» con la sigla «MI»
            for form in {value, value.upper()}:
                spans += [Span(m.start(), m.end(), kind) for m in re.finditer(rf"(?<!\w){re.escape(form)}(?!\w)", text)]
            continue
        pattern = r"\s+".join(re.escape(part) for part in fold(value).split())
        for m in re.finditer(rf"(?<!\w){pattern}(?!\w)", folded):
            if kind in _PLACE_KINDS and not text[m.start()].isupper() and m.group(0) in _COMMON_WORD_PLACES \
                    and not _PLACE_MARKER_RE.search(folded, max(0, m.start() - 20), m.start()):
                continue  # «di grado elevato», «fondi europei»
            spans.append(Span(m.start(), m.end(), kind))
    return spans


def _cf_spans(text: str) -> list[Span]:
    """Codice fiscale per forma, anche con la cifra di controllo errata; con tutte lettere (omocodia completa, o un
    codice prodotto di 16 lettere) serve il controllo giusto."""
    return [Span(m.start(), m.end(), "CF") for m in _CF_RE.finditer(text)
            if any(c.isdigit() for c in m.group(0)) or cf_valid(m.group(0))]


def _heading_name_spans(text: str) -> list[Span]:
    """Nome in testa al documento (prime righe brevi fatte solo di parole con l'iniziale maiuscola)."""
    spans, offset = [], 0
    for i, line in enumerate(text.splitlines(keepends=True)):
        stripped = line.strip()
        words = stripped.split()
        upper = {w.upper().strip(".") for w in words}
        if i < 4 and 2 <= len(words) <= 4 and all(re.fullmatch(_NAME_WORD, w) for w in words) \
                and not upper & (_HEADING_WORDS | _COMPANY_WORDS) and not upper <= _DOC_HEADING_WORDS:
            start = offset + line.index(stripped)
            spans.append(Span(start, start + len(stripped), "NOME"))
            for w in words:  # le stesse parole nel resto del testo
                for m in re.finditer(rf"(?<!\w){re.escape(fold(w))}(?!\w)", fold(text)):
                    spans.append(Span(m.start(), m.end(), "NOME"))
            break
        offset += len(line)
    return spans


def find_pii(text: str, known: dict[str, str]) -> list[Span]:
    spans = _known_spans(text, known) + _iban_spans(text) + _heading_name_spans(text)
    spans += [Span(m.start(1), m.end(1), "NOME") for m in _LABELLED_NAME_RE.finditer(text)]
    spans += [Span(m.start(2), m.end(2), _FIELD_KIND[m.group(1).lower()]) for m in _LABELLED_FIELD_RE.finditer(text)
              if not {w.upper().strip(".") for w in m.group(2).split()} & _COMPANY_WORDS]
    spans += _cf_spans(text)
    spans += [Span(m.start(1), m.end(1), "MATRICOLA") for m in _MATRICOLA_RE.finditer(text)]
    spans += [Span(m.start(1), m.end(1), "ALBO") for r in _REGISTER_RES for m in r.finditer(text)]
    spans += [Span(m.start(), m.end(), "URL") for m in _PROFILE_URL_RE.finditer(text)]
    spans += [Span(m.start(1), m.end(1), "CITTADINANZA") for m in _CITIZENSHIP_RE.finditer(text)]
    spans += [Span(m.start(), m.end(), "EMAIL") for m in _EMAIL_RE.finditer(text)]
    spans += _phone_spans(text)
    spans += [Span(m.start(), m.end(), "DOC") for r in _DOC_RES for m in r.finditer(text)]
    spans += [Span(m.start(1), m.end(1), "NASCITA") for m in _BIRTH_RE.finditer(text)]
    spans += [Span(m.start(), m.end(), "INDIRIZZO") for m in _ADDRESS_RE.finditer(text)]
    ids = [m.span() for m in _UUID_RE.finditer(text)]
    spans = [s for s in spans if not any(a <= s.start and s.end <= b for a, b in ids)]
    chosen: list[Span] = []
    for span in sorted(spans, key=lambda s: (s.start, -(s.end - s.start))):
        if not chosen or span.start >= chosen[-1].end:
            chosen.append(span)
    return chosen
