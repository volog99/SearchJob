"""Confronto del contratto letto dall'AI con le regole di legge, senza AI (spec Funzioni prima del collaudo §2.4).

Le regole, con fonte e data, stanno in `data/contratto_regole.yaml`. Una voce trovata vale solo se la sua citazione
si ritrova nel testo del documento (sul PC, dopo che il runner ha rimesso i dati veri al posto dei segnaposto):
altrimenti è «non verificabile»; lo stesso se la cifra usata dal giudizio non è nella frase citata. Una voce assente
si chiede all'azienda, mai «illegale»; se il testo è stato tagliato non si dice che manca.
"""

import math
import re
import unicodedata
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel

from searchjob.jobs.ccnl import minimum_status

RULES = Path(__file__).parent / "data" / "contratto_regole.yaml"
Status = Literal["ok", "attenzione", "manca", "non_verificabile"]
Judged = tuple[Status, str, dict[str, Any]]  # stato, regola per l'utente, regola del YAML (fonte e link)
_DAYS = {"giorni": 1.0, "settimane": 7.0, "mesi": 30.0, "anni": 365.0}
_MONTHS = {"giorni": 12 / 365, "settimane": 84 / 365, "mesi": 1.0, "anni": 12.0}
_JUDGED_BY_FIGURE = ("prova", "durata", "orario", "ferie", "non_concorrenza", "ral")  # giudicate su `numero`
_UNIT_WORDS = {"giorni": ("giorno", "giorni", "gg"), "settimane": ("settimana", "settimane"),
               "mesi": ("mese", "mesi"), "anni": ("anno", "anni")}
_NUMBER_WORDS = {w: float(n) for w, n in (
    ("un", 1), ("uno", 1), ("una", 1), ("due", 2), ("tre", 3), ("quattro", 4), ("cinque", 5), ("sei", 6),
    ("sette", 7), ("otto", 8), ("nove", 9), ("dieci", 10), ("undici", 11), ("dodici", 12), ("tredici", 13),
    ("quattordici", 14), ("quindici", 15), ("sedici", 16), ("diciotto", 18), ("venti", 20), ("ventidue", 22),
    ("ventiquattro", 24), ("venticinque", 25), ("ventisei", 26), ("ventotto", 28), ("trenta", 30),
    ("trentadue", 32), ("trentasei", 36), ("trentotto", 38), ("trentanove", 39), ("quaranta", 40),
    ("quarantacinque", 45), ("sessanta", 60), ("novanta", 90))}


class ClauseCheck(BaseModel):
    name: str
    label: str
    found: bool
    value: str | None = None
    quote: str | None = None
    status: Status
    rule: str
    source: str | None = None
    url: str | None = None


@lru_cache
def rules() -> dict[str, Any]:
    return yaml.safe_load(RULES.read_text(encoding="utf-8")) or {}


def _fold(text: str | None) -> str:
    s = unicodedata.normalize("NFD", (text or "").casefold())
    return "".join(c for c in s if not unicodedata.combining(c))


def _plain(text: str | None) -> str:
    """Solo lettere e cifre in minuscolo, senza accenti: spazi, a capo e apostrofi dell'OCR non contano."""
    return " ".join(re.findall(r"[a-z0-9]+", _fold(text)))


def quoted(quote: str | None, text: str) -> bool:
    plain = _plain(quote)
    return bool(plain) and f" {plain} " in f" {_plain(text)} "  # a parole intere: «6 mesi» non è in «16 mesi»


def figure_quoted(item: dict[str, Any], quote: str) -> bool:
    """La cifra dichiarata dall'AI sta nella frase citata, in numeri («22.000») o in lettere («sei»); per le durate
    anche accanto alla sua unità («8 mesi», «mesi 8»), così un «un» qualunque non vale come 1."""
    number = _number(item)
    if number is None:
        return False
    digits = re.sub(r"(?<=\d)[.'](?=\d{3}(?!\d))", "", quote.casefold())  # separatore delle migliaia
    tokens = re.findall(r"\d+(?:\.\d+)?|[a-z]+", _fold(re.sub(r"(?<=\d),(?=\d)", ".", digits)))
    units = _UNIT_WORDS.get(item.get("unita") or "")
    for i, token in enumerate(tokens):
        value = float(token) if token[0].isdigit() else _NUMBER_WORDS.get(token)
        if value is None or abs(value - number) > 1e-6:
            continue
        if units is None or set(units) & set(tokens[max(0, i - 1):i + 3]):
            return True
    return False


def _clauses(extracted: Any) -> dict[str, dict[str, Any]]:
    """Le voci della risposta per nome; tutto ciò che non ha la forma attesa si ignora (risposta vuota o sporca)."""
    raw = extracted.get("clausole") if isinstance(extracted, dict) else None
    out: dict[str, dict[str, Any]] = {}
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict) and isinstance(item.get("nome"), str) and item.get("trovata") is True:
            out.setdefault(item["nome"], item)
    return out


def _number(item: dict[str, Any] | None) -> float | None:
    value = (item or {}).get("numero")
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def _days(item: dict[str, Any] | None) -> float | None:
    """La durata in giorni di calendario (un mese = 30), o None senza numero o unità."""
    number, unit = _number(item), (item or {}).get("unita")
    return number * _DAYS[unit] if number is not None and unit in _DAYS else None


def _months(item: dict[str, Any] | None) -> float | None:
    """La durata in mesi: «1 anno» sono 12 mesi, non 365 giorni divisi per 30."""
    number, unit = _number(item), (item or {}).get("unita")
    return number * _MONTHS[unit] if number is not None and unit in _MONTHS else None


def _rule(key: str) -> dict[str, Any]:
    return dict(rules()["regole"][key])


def _warn(rule: dict[str, Any], why: str) -> tuple[Status, str, dict[str, Any]]:
    return "attenzione", f"{why}. {rule['testo']}", rule


def _ok(rule: dict[str, Any]) -> tuple[Status, str, dict[str, Any]]:
    return "ok", rule["testo"], rule


def _probation(found: dict[str, dict[str, Any]]) -> tuple[Status, str, dict[str, Any]] | None:
    days = _days(found.get("prova"))
    term = _days(found.get("durata"))
    if days is None:
        return None
    short = _rule("prova_a_termine")
    if term is not None and term <= 365:  # contratto a termine fino a 12 mesi: prova proporzionale
        cap = short["giorni_massimi_fino_a_6_mesi"] if term <= 183 else short["giorni_massimi_fino_a_12_mesi"]
        limit = min(cap, max(short["giorni_minimi"], math.floor(term / short["giorni_di_calendario_per_giorno"])))
        if days > limit:
            return _warn(short, f"Per un contratto di {round(term / 30)} mesi la prova arriva a circa {limit} "
                                f"giorni, qui è più lunga")
        return _ok(short)
    rule = _rule("prova")
    if days > rule["mesi_massimi"] * 30.5:
        return _warn(rule, "Prova più lunga di 6 mesi")
    return _ok(rule)


def _term(found: dict[str, dict[str, Any]]) -> tuple[Status, str, dict[str, Any]] | None:
    months = _months(found.get("durata"))
    if months is None:
        return None
    rule = _rule("durata")
    if months > rule["mesi_massimi"]:
        return _warn(rule, f"Durata oltre i {rule['mesi_massimi']} mesi")
    if months > rule["mesi_senza_condizioni"]:
        return _warn(rule, f"Durata oltre i {rule['mesi_senza_condizioni']} mesi")
    return _ok(rule)


def _hours(found: dict[str, dict[str, Any]]) -> tuple[Status, str, dict[str, Any]] | None:
    hours = _number(found.get("orario"))
    if hours is None:
        return None
    rule = _rule("orario")
    if hours > rule["media_massima"]:
        return _warn(rule, f"{hours:g} ore: sopra la media massima di {rule['media_massima']}")
    if hours > rule["ore_normali"]:
        return _warn(rule, f"{hours:g} ore: le ore oltre le {rule['ore_normali']} sono straordinario")
    return _ok(rule)


def _holidays(found: dict[str, dict[str, Any]]) -> tuple[Status, str, dict[str, Any]] | None:
    item = found.get("ferie")
    number, unit = _number(item), (item or {}).get("unita")
    rule = _rule("ferie")
    if number is None or unit not in ("giorni", "settimane"):
        return None
    short = number < rule["settimane_minime"] if unit == "settimane" else number < rule["giorni_minimi"]
    return _warn(rule, "Meno di 4 settimane di ferie") if short else _ok(rule)


def _non_compete(found: dict[str, dict[str, Any]]) -> tuple[Status, str, dict[str, Any]] | None:
    days = _days(found.get("non_concorrenza"))
    if days is None:
        return None
    rule = _rule("non_concorrenza")
    manager = "dirigent" in _plain(f"{(found.get('livello') or {}).get('valore')} "
                                   f"{(found.get('ccnl') or {}).get('valore')}")
    years = rule["anni_massimi_dirigenti"] if manager else rule["anni_massimi"]
    if days > years * 366:
        return _warn(rule, f"Durata oltre i {years} anni: per legge si riduce a {years}")
    return _ok(rule)


def _pay(found: dict[str, dict[str, Any]]) -> tuple[Status, str, dict[str, Any]] | None:
    ral = _number(found.get("ral"))
    # il confronto legge le frasi citate (ritrovate nel documento), non il riassunto che ne fa l'AI
    ccnl, level, time, term = ((found.get(name) or {}).get("citazione") or ""
                               for name in ("ccnl", "livello", "orario", "durata"))
    if ral is None:
        return None
    rule = _rule("minimo")
    hours = _number(found.get("orario"))  # minimi a tempo pieno: con un part-time il confronto non vale
    weekly = f", {round(hours)} ore settimanali" if hours is not None and 0 < hours < 100 else ""
    # «part-time» può essere scritto senza ore nell'orario o nella durata
    label, status, _ = minimum_status(f"CCNL {ccnl}, {level}{weekly}, {time}, {term}", ral)
    if status == "sotto":
        return _warn(rule, f"RAL sotto il minimo del CCNL {label}")
    if status is None:
        return "non_verificabile", f"Non posso confrontarla con il minimo: {label}, livello o orario a tempo pieno " \
                                   "non noti. " + rule["testo"], rule
    return "ok", f"RAL {status} del CCNL {label}. {rule['testo']}", rule


def _info(key: str) -> tuple[Status, str, dict[str, Any]]:
    rule = _rule(key)
    return "attenzione", rule["testo"], rule


def evaluate(extracted: Any, text: str, *, truncated: bool = False) -> list[ClauseCheck]:
    """Le voci in ordine di pagina, ognuna con stato, regola e fonte. `text`: il testo del documento sul PC;
    `truncated`: l'AI ne ha letto solo la prima parte."""
    claimed = _clauses(extracted)
    found: dict[str, dict[str, Any]] = {}  # solo le voci con la citazione ritrovata: le altre non pesano sui giudizi
    doubtful: set[str] = set()  # voci il cui dato non si può usare
    for name, entry in claimed.items():
        quote = entry.get("citazione")
        if not isinstance(quote, str) or not quoted(quote, text):
            doubtful.add(name)
            continue
        found[name] = entry
        if name in _JUDGED_BY_FIGURE and _number(entry) is not None and not figure_quoted(entry, quote):
            doubtful.add(name)
            found[name] = {**entry, "numero": None, "valore": None}
    if truncated:  # durata e orario possono stare nella parte non letta
        doubtful |= {"durata", "orario"} - claimed.keys()
    cfg = rules()
    checks: dict[str, Callable[[], Judged | None]] = {
        "prova": lambda: _probation(found), "durata": lambda: _term(found), "orario": lambda: _hours(found),
        "ferie": lambda: _holidays(found), "non_concorrenza": lambda: _non_compete(found),
        "ral": lambda: _pay(found), "patto_stabilita": lambda: _info("patto_stabilita")}
    needs = {"prova": "durata", "ral": "orario"}  # il giudizio dipende anche da quest'altra voce
    items: list[ClauseCheck] = []
    for name, voice in cfg["voci"].items():
        item = claimed.get(name)
        missing = voice["se_manca"]
        if missing == "patto" and "non_concorrenza" not in found:
            continue  # compenso e luogo si chiedono solo se c'è il patto
        base = {"name": name, "label": voice["etichetta"], "found": name in found}
        if item is None:
            if truncated:
                items.append(ClauseCheck(**base, status="non_verificabile", rule=cfg["testi"]["tagliato"]))
                continue
            if missing == "bene":
                items.append(ClauseCheck(**base, status="ok", rule=voice["assente"]))
                continue
            rule = _rule("non_concorrenza") if missing == "patto" else {}
            status: Status = "attenzione" if missing == "patto" else "manca"
            why = cfg["testi"]["manca"] + (f". {rule['testo']}" if rule else "")
            items.append(ClauseCheck(**base, status=status, rule=why, source=rule.get("fonte"), url=rule.get("url")))
            continue
        shown = found.get(name, item)
        value = shown.get("valore") if isinstance(shown.get("valore"), str) else None
        quote = item.get("citazione") if isinstance(item.get("citazione"), str) else None
        base |= {"value": value, "quote": quote}
        if name in doubtful:
            why = cfg["testi"]["cifra" if name in found else "citazione"]
            items.append(ClauseCheck(**base, status="non_verificabile", rule=why))
            continue
        judged = checks[name]() if name in checks else None
        if judged is None:
            items.append(ClauseCheck(**base, status="ok", rule="Trovato nel testo"))
            continue
        status, why, rule = judged
        # una prova oltre i 6 mesi resta un avviso; la RAL «sotto» no: con un part-time il confronto non vale
        if needs.get(name) in doubtful and (status == "ok" or name == "ral"):
            status, why = "non_verificabile", f"{cfg['testi']['dipende']}. {rule['testo']}"
        items.append(ClauseCheck(**base, status=status, rule=why, source=rule.get("fonte"), url=rule.get("url")))
    return items
