"""Appigli di una frase (spec 2026-12-07 §6.5): ciò che la rende un fatto da citare dalla scheda.

Una frase è un fatto solo se ha un appiglio: un numero (anche in lettere), un nome proprio che non sia del
destinatario o dell'annuncio, un ruolo, una competenza, una lingua, una patente o un titolo di studio. Formule,
verbi e aggettivi comuni sono liberi. Destinatario e annuncio si riconoscono dalla forma (titoli come «Dott.»,
«candidatura per…», «annuncio su…»): `provenance(master, text)` non riceve l'annuncio, quindi ogni altro nome che
la scheda non conosce resta un fatto e blocca (lato prudente).
"""

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

HookKind = Literal["numero", "nome", "ruolo", "studio", "competenza", "lingua", "patente"]


@dataclass(frozen=True)
class Hook:
    kind: HookKind
    value: str  # radice della parola, `n:<numero>` o `cat:<categoria della patente>`


def fold(text: str) -> str:
    s = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word[-1] in "aeio" else word


def _words(raw: str) -> frozenset[str]:
    return frozenset(raw.split())


_UNITS = ["", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove"]
_TEENS = ["dieci", "undici", "dodici", "tredici", "quattordici", "quindici", "sedici", "diciassette", "diciotto",
          "diciannove"]
_TENS = ["venti", "trenta", "quaranta", "cinquanta", "sessanta", "settanta", "ottanta", "novanta"]
NUMBER_WORDS = {w: i for i, w in enumerate(_UNITS) if i > 1} | {w: 10 + i for i, w in enumerate(_TEENS)}
for _t, _ten in enumerate(_TENS):
    for _u, _unit in enumerate(_UNITS):
        NUMBER_WORDS[(_ten[:-1] if _unit[:1] in ("u", "o") else _ten) + _unit] = 20 + 10 * _t + _u
NUMBER_WORDS |= {"cento": 100, "mille": 1000}  # «uno» e «una» restano articoli

MONTHS = {m: i + 1 for i, m in enumerate(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}

# Parole di servizio: articoli, preposizioni, pronomi, verbi e aggettivi comuni, formule di una lettera, generici.
VOCAB = _words("""
a ad al allo alla ai agli alle all anche ancora altro altra altri altre avere avendo avuto aver ho hai ha abbiamo
avete hanno avevo aveva avrei avrebbe che chi ci con col come cosi cui da dal dallo dalla dai dagli dalle dall dei
degli del dell della delle dello di dove e ed essere essendo stato stata stati sono sei siamo siete ero era sarei
sara saro sarebbe fra gli il in io la le lei li lo loro lui ma me mi mia mie miei mio molto molta molti molte ne nei
negli nel nell nella nelle nello noi non o oppure per perche piu poi poiche presso proprio qua quale quali quando
quanto quella quelle quelli quello questa queste questi questo se si sia sotto su sua sue sul sull sulla sulle sullo
suo suoi tale tra tutta tutte tutti tutto un una uno vi voi vostra vostre vostri vostro gia sempre mai ogni oltre
inoltre durante mentre quindi dunque infatti pertanto tuttavia circa ecc anni anno mesi mese ore giorni settimana
gentile gentilissimo gentilissima gentilissimi egregio egregia egregi spett spettabile gent mo ma le dott ssa sig ra
signor signora signore sigg cortese attenzione buongiorno buonasera salve grazie ringrazio ringraziando ringraziamo
ringraziandovi ringraziandola cordiali cordialmente distinti saluti saluto porgo fede resto rimango restando
rimanendo disposizione disponibile disponibili disponibilita colloquio incontro conoscervi conoscerla presente
allego allegato allegata allegati invio inviare oggetto candidatura candidature candidarmi candido candidando
propormi propongo proporre posizione ruolo figura profilo mansione mansioni posto lavoro lavori lavorare lavorato
lavorando lavoravo lavoro impiego occupazione esperienza esperienze professionale professionali
azienda aziende societa ditta impresa gruppo team squadra sede ufficio risorse umane personale direzione
selezione annuncio annunci inserzione offerta proposta opportunita sito portale pagina pubblicato pubblicata
curriculum vitae cv lettera motivazione motivazionale spontanea desidero desiderei vorrei vorrebbe credo ritengo
penso spero sperando auspico confido sono felice lieto lieta entusiasta interessato interessata interessati
motivato motivata motivati convinto convinta certo certa sicuro sicura onorato onorata grato grata preciso precisa
puntuale puntuali affidabile affidabili serio seria dinamico dinamica dinamici flessibile flessibili organizzato
organizzata ordinato ordinata volenteroso volenterosa solare paziente determinato determinata attento attenta
responsabile responsabili autonomo autonoma autonomia curioso curiosa capace capaci veloce rapido rapida
persona carattere predisposizione passione voglia crescere crescita imparare apprendere migliorare contribuire
mettere frutto portare offrire dare valore successo obiettivi obiettivo realta contesto ambiente settore ambito
campo realizzare svolgere svolto svolgevo seguito gestito gestire gestivo coordinato coordinavo coordinare
occupato occupata occupo occupavo occupandomi mi occupavo occupandosi maturato maturata acquisito acquisita
conseguito conseguita ottenuto ottenuta frequentato frequentata possiedo possesso automunito automunita munito
munita patente buona buone buon ottima ottime ottimo discreta discreto base principali comuni pratica pratiche
teorica conoscenza conoscenze competenza competenze capacita abilita doti qualita tecniche organizzative
organizzativa comunicative comunicativa relazionali relazionale gestionali gestionale informatiche informatica
linguistiche problem solving lavorare pressione orari turni turno notturni festivi weekend trasferte trasferta
straordinari subito immediata immediatamente tempo pieno parziale part full time contratto determinato
indeterminato computer pc programmi strumenti attrezzature macchinari pacchetto uso utilizzo colleghi collega
clienti cliente merce merci ordine ordini attivita compiti incarico incarichi bene meglio ancora nuovo nuova nuove
nuovi grande grandi piccolo piccola importante interessante stimolante vostro abito vivo risiedo residente vicino
vicina pochi minuti chilometri km zona città citta paese italia italiano italiana madrelingua srl spa snc sas srls
coop cordiale scrivo scrivere contattarmi contattare telefono email mail recapito recapiti indirizzo distinte
prima dopo infine oggi ora adesso attualmente recentemente li la qui qua ultimi ultimo ultima ultime precedente
precedenti successivamente insieme fino finora tuttora purtroppo naturalmente sicuramente certamente adatte adatto
adatta adatti necessarie necessari necessaria richieste richiesti richiesta giuste giusti giusta utili utile varie
vari diverse diversi specifiche specifici solide solida solido approfondita approfondite ritengo avere
so conosco padroneggio abilitato abilitata usare utilizzare adoperare guidare manovrare parlo parla parlare imparato imparare letto visto
""")

# Fine parola tipica di verbi, avverbi e nomi astratti: in testa alla frase non è un nome proprio.
_COMMON_ENDINGS = ("avo", "evo", "ivo", "iva", "are", "ere", "ire", "ato", "ata", "ati", "ate", "ito", "ita", "iti",
                   "uto", "uta", "ando", "endo", "mente", "isco", "iamo", "ione", "ioni", "ezza", "enza", "enze",
                   "anza", "ale", "ali", "ile", "ili", "oso", "osa", "ico", "ica", "ismo")

_ROLES = _words("""
addetto addetta addetti addette operaio operaia operai impiegato impiegata impiegati commesso commessa commessi
cuoco cuoca cuochi chef idraulico meccanico meccanici avvocato avvocata medico ingegnere ingegneri architetto
architetta geometra geometri contabile segretario segretaria receptionist badante badanti colf babysitter docente
docenti insegnante insegnanti maestro maestra professore professoressa developer consulente consulenti agente
agenti rappresentante rappresentanti conducente conducenti facchino facchini fattorino fattorini rider bracciante
braccianti custode custodi vigilante direttrice dirigente dirigenti manager caporeparto capoturno capocantiere
tirocinante tirocinanti assistente assistenti gommista lavapiatti steward hostess interprete interpreti designer
fotografo fotografa falegname falegnami imbianchino imbianchini pizzaiolo pizzaioli fornaio fornai macellaio
macellai benzinaio marinaio calzolaio oss asa sarto sarta bidello bidella portinaio portinaia elettrauto cameriera
cameriere infermiera cassiera magazziniera parrucchiera giardiniera pasticciera panettiera ragioniera
""")
_ROLE_SUFFIXES = ("iere", "ieri", "tore", "tori", "trice", "trici", "ista", "isti", "iste", "logo", "loga", "logi")
_NOT_ROLES = _words("""
cantiere cantieri quartiere quartieri mestiere mestieri sentiere sentieri bicchiere bicchieri pensieri volentieri
stranieri straniere forestieri cavalieri maniere carriere barriere frontiere bandiere preghiere miniere riviere
tastiere settore settori fattore fattori motore motori vettore vettori datore datori lavoratore lavoratori
lavoratrice lavoratrici contatore trattore trattori fornitore fornitori vista viste visti lista liste pista piste
conquista conquiste rivista riviste intervista interviste acquisti acquista prevista previste previsti insista
esista esiste resista assista consista ottimista ottimisti realista realisti perfezionista perfezionisti altruista
altruisti misti tristi svista provvista catalogo dialogo prologo analogo analoga epilogo monologo elevatore
elevatori escavatore escavatori sollevatore sollevatori generatore generatori trasformatore condizionatore
""")
_LANGUAGES = _words("""
inglese francese tedesco spagnolo portoghese russo cinese arabo rumeno romeno albanese ucraino polacco giapponese
olandese greco turco hindi bengalese
""")
# Titoli davanti al nome del destinatario, e ciò che può seguirli («Spett.le», «Dott.ssa», «delle risorse umane»).
_TITLES = _words("""
gentile gentilissimo gentilissima gentilissimi egregio egregia egregi spett spettabile gent egr dott dottor dottore
dottoressa dr sig signor signora signore sigg ing avv prof geom rag arch attenzione
""")
_TITLE_FILLERS = _TITLES | _words("""
le mo ma ssa ra re mi del della dello dei degli delle ufficio risorse umane personale direzione selezione
responsabile responsabili direttore direttrice azienda societa ditta spa srl snc sas srls
""")
# Parole che aprono il riferimento all'annuncio: ciò che segue è del lavoro offerto, non dell'utente.
_ANCHORS = _words("""
candidatura candidature candidarmi candido candidando propormi propongo proporre annuncio annunci inserzione offerta
selezione oggetto ricerca ricercate cercate
""")
_CONNECTORS = _ANCHORS | _words("""
per come di a al alla allo ai agli alle all il la lo l i gli le da dal dalla del della dello dei degli delle dell
vostro vostra vostri vostre posizione ruolo figura profilo mansione posto lavoro aperta aperto aperte ricercata
ricercato ricercati presso in su sul sulla sito portale pagina pubblicato pubblicata apparso apparsa nella nel
azienda societa sede e ed rif riferimento n nr codice cod junior senior spontanea un una uno nuovo nuova srl spa snc
sas srls s r p cv mia mio
""")
_REF_WORDS = _words("rif riferimento n nr codice cod id")
ABBREVIATIONS = _words("dott ssa dr sig ra sigg ing avv prof geom rag arch egr gent mo ma spett le ecc es rif n nr "
                       "tel cell cod ca pag art cfr")
_COMPETENCE = [tuple(a.split()) for a in (
    "conosco", "conoscenza", "conoscenze", "padroneggio", "utilizzo", "uso", "competenza", "competenze", "abilitato",
    "abilitata", "so", "capace di", "in grado di", "esperienza con", "esperienza nell uso")]
_STUDY = {"laure": "laurea", "diplom": "diploma", "attestat": "attestato", "certificat": "certificazione",
          "master": "master", "dottorat": "dottorato", "qualifica": "qualifica", "patentin": "patentino",
          "abilitazion": "abilitazione", "corso": "corso", "corsi": "corso"}
STUDY_WORDS = frozenset(_STUDY.values())
_SPAN_STOP = _words("ho ha abbiamo sono mi dove che ma mentre perche quando poiche inoltre anche oltre se presso "
                    "durante grazie come parlo so conosco possiedo utilizzo uso abito vivo")
_STOP_PUNCT = set(",;:!?")
_WRAPPED = 60  # caratteri: una riga così lunga senza punto finale è un paragrafo andato a capo, non un'intestazione
_CAT = r"(?:[A-E]{1,2}[0-9]?|CQC)"
PATENTE_RE = re.compile(rf"\bpatent[ei]\s+({_CAT}(?:\s*(?:,|/|\be\b)\s*{_CAT})*)\b", re.I)
_TOKEN_RE = re.compile(r"[^\W\d_]+|\d+")
_SPLIT_RE = re.compile(r"(?<=[.!?;])\s+(?=[A-ZÀ-Ý«\"])")
_DATE_LINE_RE = re.compile(
    rf"^(?:[a-z' ]{{2,40}},\s*)?(?:li |il )?(?:\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}|\d{{1,2}} (?:{'|'.join(MONTHS)}) "
    r"\d{4})\.?$")


def study_word(word: str) -> str | None:
    """«laureato», «diplomata», «attestati»: il titolo di studio a cui si riferisce la parola."""
    return next((v for k, v in _STUDY.items() if word.startswith(k)), None)


def is_role(word: str) -> bool:
    return word in _ROLES or (len(word) >= 6 and word.endswith(_ROLE_SUFFIXES) and word not in _NOT_ROLES)


def to_digits(text: str) -> str:
    """«dieci anni» → «10 anni»: i numeri in lettere si confrontano come le cifre."""
    return _TOKEN_RE.sub(lambda m: str(NUMBER_WORDS.get(fold(m.group()), m.group())), text)


def sentences(text: str) -> list[str]:
    """Frasi della lettera: una riga per volta, senza tagliare «Dott. Rossi». Una riga senza punteggiatura finale
    continua nella successiva se questa comincia in minuscolo o se è lunga come un paragrafo andato a capo."""
    lines: list[str] = []
    blank = True  # una riga vuota chiude sempre il paragrafo
    for line in (raw.strip() for raw in text.splitlines()):
        if not line:
            blank = True
            continue
        if not blank and lines[-1][-1] not in ".!?;:," and (line[0].islower() or len(lines[-1]) >= _WRAPPED):
            lines[-1] += " " + line
        else:
            lines.append(line)
        blank = False
    out: list[str] = []
    for line in lines:
        parts: list[str] = []
        for part in _SPLIT_RE.split(line):
            last = _TOKEN_RE.findall(parts[-1])[-1:] if parts else []
            if last and fold(last[0]) in ABBREVIATIONS:
                parts[-1] += " " + part
            else:
                parts.append(part)
        out += [p.strip() for p in parts if p.strip()]
    return out


def is_date_line(sentence: str) -> bool:
    """«Lecco, 7 dicembre 2026» in testa alla lettera."""
    return bool(_DATE_LINE_RE.match(" ".join(fold(sentence).split())))


@dataclass
class _Token:
    raw: str
    word: str
    start: int
    stop_before: bool  # punteggiatura che chiude la frase o l'inciso tra questa parola e la precedente
    first: bool  # in testa alla frase o dopo «:»


def _tokens(sentence: str) -> list[_Token]:
    out: list[_Token] = []
    prev_end, prev_word = 0, ""
    for m in _TOKEN_RE.finditer(sentence):
        gap = sentence[prev_end:m.start()]
        dot = "." in gap and not (len(prev_word) == 1 or prev_word in ABBREVIATIONS)
        out.append(_Token(m.group(), fold(m.group()), m.start(), bool(_STOP_PUNCT & set(gap)) or dot, not out or ":" in gap))
        prev_end, prev_word = m.end(), fold(m.group())
    return out


def _span(tokens: list[_Token], start: int, keep: Callable[[int], bool]) -> set[int]:
    """Indici delle parole che seguono `start` finché `keep(i)` vale e non c'è punteggiatura in mezzo."""
    out: set[int] = set()
    for i in range(start, len(tokens)):
        if (tokens[i].stop_before and not (i == start and tokens[i - 1].word == "oggetto")) or not keep(i):
            break
        out.add(i)
    return out


def _is_name(tokens: list[_Token], i: int, known: frozenset[str]) -> bool:
    t = tokens[i]
    if len(t.raw) < 2 or not t.raw[0].isupper() or t.word in VOCAB or t.word in MONTHS or t.raw.isdigit():
        return False
    if not t.first or stem(t.word) in known or t.raw.isupper():
        return True
    nxt = tokens[i + 1] if i + 1 < len(tokens) else None
    if nxt and nxt.raw[0].isupper() and nxt.word not in VOCAB and not nxt.stop_before:
        return True
    return not t.word.endswith(_COMMON_ENDINGS)


def hooks(sentence: str, known_names: frozenset[str] = frozenset()) -> list[Hook]:
    """Gli appigli della frase (già con i numeri in cifre). `known_names`: radici dei nomi della scheda."""
    toks = _tokens(sentence)
    exempt: set[int] = set()
    for i, t in enumerate(toks):
        if t.word in _TITLES:  # destinatario: «Egregio Dott. Rossi», «Gentile responsabile delle risorse umane»
            exempt |= _span(toks, i + 1, lambda j: toks[j].word in _TITLE_FILLERS or toks[j].raw[0].isupper()
                            or is_role(toks[j].word))
        if t.word in _ANCHORS:  # annuncio: «candidatura per la posizione di magazziniere – rif. 123»
            exempt |= _span(toks, i + 1, lambda j: toks[j].word in _CONNECTORS or is_role(toks[j].word)
                            or (toks[j].raw[0].isupper() and not toks[j].raw.isdigit())
                            or (toks[j].raw.isdigit() and toks[j - 1].word in _REF_WORDS))
    patente = [(m.start(), m.end()) for m in PATENTE_RE.finditer(sentence)]
    found: dict[str, HookKind] = {}
    for m in PATENTE_RE.finditer(sentence):
        found["patent"] = "patente"
        for cat in re.split(r"\s*(?:,|/|\be\b)\s*", m.group(1), flags=re.I):
            found[f"cat:{cat.upper()}"] = "patente"
    words = [t.word for t in toks]
    for i, t in enumerate(toks):
        study = study_word(t.word)
        if study and not (study == "corso" and i and toks[i - 1].word in ("nel", "del", "in", "durante")):
            found.setdefault(stem(study), "studio")
            _add_span(found, toks, i + 1, "studio")
        for anchor in _COMPETENCE:
            if tuple(words[i:i + len(anchor)]) == anchor:
                _add_span(found, toks, i + len(anchor), "competenza")
    for i, t in enumerate(toks):
        if i in exempt:
            continue
        inside_patente = any(a <= t.start < b for a, b in patente)
        if t.raw.isdigit():
            found.setdefault(f"n:{int(t.raw)}", "numero")
        elif t.word in MONTHS and i + 1 < len(toks) and len(toks[i + 1].raw) == 4 and toks[i + 1].raw.isdigit():
            found.setdefault(f"n:{MONTHS[t.word]}", "numero")
        elif t.word in _LANGUAGES:
            found.setdefault(stem(t.word), "lingua")
        elif is_role(t.word):
            found.setdefault(stem(t.word), "ruolo")
        elif not inside_patente and _is_name(toks, i, known_names):
            found.setdefault(stem(t.word), "nome")
    return [Hook(kind, value) for value, kind in found.items()]



def _add_span(found: dict[str, HookKind], toks: list[_Token], start: int, kind: HookKind) -> None:
    for j in _span(toks, start, lambda j: toks[j].word not in _SPAN_STOP):
        w = toks[j].word
        if w not in VOCAB and w not in _LANGUAGES and w not in NUMBER_WORDS and len(w) >= 3 and not w.isdigit():
            found.setdefault(stem(w), kind)
