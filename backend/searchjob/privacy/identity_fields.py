"""Testo di un documento d'identità verso il cloud: righe MRZ e valori dei campi personali tolti (spec provider AI
liberi §5.3; difetto 1 della prova P5). I valori si tolgono dall'etichetta, non dal profilo: valgono anche con il
profilo vuoto o di un'altra persona. Solo per i documenti d'identità: un'etichetta senza due punti qui basta."""

import re

from searchjob.privacy.destination import strip_mrz

OMITTED = "[omesso]"
# Etichette italiane dei campi personali (le più lunghe prima: l'alternativa si prova in ordine)
_IT = (r"cognome e nome|nome e cognome|cognome|nome|nomi|luogo e data di nascita|data e luogo di nascita"
       r"|luogo di nascita|data di nascita|nat[oa] il|nat[oa] a|indirizzo di residenza|indirizzo|residenza"
       r"|domicilio|codice fiscale|cod\. ?fiscale|c\. ?f\.|numero (?:del )?documento|n[.°º]? ?documento"
       r"|documento (?:n[.°º]?|nr\.?|numero)|(?:carta d(?:'|i )?identit[aà]|passaporto|patente)(?: di guida)? (?:n[.°º]?|nr\.?|numero)")
# Traduzioni stampate accanto, inglese e francese («COGNOME / SURNAME», «Cognome/Surname/Nom (1)» del passaporto)
_EN = (r"surname|given names?|name|place and date of birth|date and place of birth|place of birth|date of birth"
       r"|address|residence|fiscal code|tax code|personal no\.?|document (?:no\.?|number)|passport no\.?|card no\.?"
       r"|nom|pr[ée]noms?|lieu et date de naissance|date et lieu de naissance|lieu de naissance|date de naissance"
       r"|adresse|domicile")
_END = r"(?![\w'])"
# dopo «/» anche una parola di un'altra lingua è etichetta, se dopo viene un'altra «/» o il numero «(n)» del campo
_HEADER = re.compile(
    rf"(?<!\w)(?<!\w')(?:{_IT}|{_EN}){_END}"
    rf"(?:\s*\(\d{{1,2}}[a-z]?\)|\s*[/|]\s*(?:(?:{_IT}|{_EN}){_END})?|\s+(?:{_EN}){_END}"
    r"|\s*/[^/\n():]{1,40}?(?=\s*(?:/|\(\d)))*"
    r"[ \t]*[:.]?", re.I)
# a inizio riga: davanti solo rumore dell'OCR («|| », «_ », «— », «‘») o il numero del campo
_LINE_START = re.compile(r"[\W_]*(?:\(?\d{1,2}[a-z]?[.)][\W_]*)?")
_BORN = re.compile(r"nat[oa] il", re.I)
_BIRTHPLACE = re.compile(r"^([\W_]*a\s+)\S.*$", re.I)  # «a CREMA ( CR )» sotto «nato il …» nella carta cartacea
_ALNUM = re.compile(r"[^\W_]")
_FIELD_NO = re.compile(r"\(\s*[^\W_]{0,2}\s*\)?")  # numero del campo, anche letto male: «(l)», «(I)», «(1»
_TWO_ALNUM = re.compile(r"[^\W_]{2}")  # un valore vero ha almeno due lettere o cifre di fila
# Patente europea: 1 cognome, 2 nome, 3 data e luogo di nascita, 5 numero, 8 residenza (4a-4c e 9 restano)
_LICENCE = re.compile(r"PATENTE|DRIVING LICEN[CS]E|PERMIS DE CONDUIRE", re.I)
_LICENCE_FIELD = re.compile(r"^(\s*[12358]\.[ \t]+)(\S.*)$")


def _mask_line(line: str) -> tuple[str, bool, bool]:
    """(riga con i valori tolti, True se la riga è fatta solo di etichette e i valori sono sulla riga dopo, True se
    c'è «nato il»)."""
    start = _LINE_START.match(line)
    headers: list[re.Match[str]] = []
    for m in _HEADER.finditer(line):
        at_start = start is not None and m.start() == start.end()
        if headers or at_start or m.group(0).rstrip().endswith(":"):
            headers.append(m)
    if not headers:
        return line, False, False
    out, last, values = [], 0, False
    for i, m in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(line)
        value = line[m.end():end]
        out.append(line[last:m.end()])
        if _TWO_ALNUM.search(_FIELD_NO.sub("", value)):
            values = True
            lead = value[:len(value) - len(value.lstrip())]
            trail = value[len(value.rstrip()):]
            out.append(f"{lead}{OMITTED}{trail}")
        else:
            out.append(value)
        last = end
    out.append(line[last:])
    return "".join(out), not values, any(_BORN.match(m.group(0)) for m in headers)


def strip_identity(text: str) -> str:
    """Righe MRZ tolte, poi i valori dei campi etichettati: sulla stessa riga («Cognome: ROSSINI», «Cognome ROSSINI
    Nome GIULIA») o sulle righe dopo un'etichetta senza valore («COGNOME / SURNAME» e a capo «ROSSINI»)."""
    text = strip_mrz(text)
    licence = bool(_LICENCE.search(text))
    out: list[str] = []
    pending = 0  # righe di valori attese dopo le righe fatte solo di etichette
    born = 0  # righe in cui cercare «a <luogo>» dopo «nato il» (in mezzo può esserci «(atto n. …)»)
    for line in text.split("\n"):
        if licence and (field := _LICENCE_FIELD.match(line)):
            out.append(field.group(1) + OMITTED)
            continue
        masked, labels_only, has_born = _mask_line(line)
        place = _BIRTHPLACE.match(line) if born else None
        if _ALNUM.search(line):
            born = max(born - 1, 0)
        if masked != line or labels_only:
            out.append(masked)
            pending += labels_only
            born = 2 if has_born else born
        elif place:
            out.append(place.group(1) + OMITTED)
            born = 0
        elif pending and _ALNUM.search(line):
            out.append(line[:len(line) - len(line.lstrip())] + OMITTED)
            pending -= 1
        else:
            out.append(line)
    return "\n".join(out)
