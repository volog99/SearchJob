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
# Traduzioni inglesi stampate accanto («COGNOME / SURNAME»)
_EN = (r"surname|given names?|name|place and date of birth|date and place of birth|place of birth|date of birth"
       r"|address|residence|fiscal code|tax code|personal no\.?|document (?:no\.?|number)|passport no\.?|card no\.?")
_HEADER = re.compile(
    rf"(?<![\w'])(?:{_IT}|{_EN})(?![\w'])"
    rf"(?:\s*\(\d{{1,2}}[a-z]?\)|\s*[/|]\s*(?:(?:{_IT}|{_EN})(?![\w']))?|\s+(?:{_EN})(?![\w']))*"
    r"[ \t]*[:.]?", re.I)
_LINE_START = re.compile(r"\s*(?:[-|•*]\s*)?(?:\(?\d{1,2}[a-z]?[.)]\s*)?")
# Patente europea: 1 cognome, 2 nome, 3 data e luogo di nascita, 5 numero, 8 residenza (4a-4c e 9 restano)
_LICENCE = re.compile(r"PATENTE|DRIVING LICEN[CS]E|PERMIS DE CONDUIRE", re.I)
_LICENCE_FIELD = re.compile(r"^(\s*[12358]\.[ \t]+)(\S.*)$")


def _mask_line(line: str) -> tuple[str, bool]:
    """(riga con i valori tolti, True se la riga è fatta solo di etichette e i valori sono sulla riga dopo)."""
    start = _LINE_START.match(line)
    headers: list[re.Match[str]] = []
    for m in _HEADER.finditer(line):
        at_start = start is not None and m.start() == start.end()
        if headers or at_start or m.group(0).rstrip().endswith(":"):
            headers.append(m)
    if not headers:
        return line, False
    out, last, values = [], 0, False
    for i, m in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(line)
        value = line[m.end():end]
        out.append(line[last:m.end()])
        if value.strip():
            values = True
            lead = value[:len(value) - len(value.lstrip())]
            trail = value[len(value.rstrip()):]
            out.append(f"{lead}{OMITTED}{trail}")
        else:
            out.append(value)
        last = end
    out.append(line[last:])
    return "".join(out), not values


def strip_identity(text: str) -> str:
    """Righe MRZ tolte, poi i valori dei campi etichettati: sulla stessa riga («Cognome: ROSSINI», «Cognome ROSSINI
    Nome GIULIA») o sulle righe dopo un'etichetta senza valore («COGNOME / SURNAME» e a capo «ROSSINI»)."""
    text = strip_mrz(text)
    licence = bool(_LICENCE.search(text))
    out, pending = [], 0  # righe di valori attese dopo le righe fatte solo di etichette
    for line in text.split("\n"):
        if licence and (field := _LICENCE_FIELD.match(line)):
            out.append(field.group(1) + OMITTED)
            continue
        masked, labels_only = _mask_line(line)
        if masked != line or labels_only:
            out.append(masked)
            pending += labels_only
        elif pending and line.strip():
            out.append(line[:len(line) - len(line.lstrip())] + OMITTED)
            pending -= 1
        else:
            out.append(line)
    return "\n".join(out)
