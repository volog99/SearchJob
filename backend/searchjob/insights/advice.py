"""Consigli di «Andamento»: decisi da regole fisse, in locale (spec funzioni prima del collaudo §2.9).

L'AI scrive solo il testo dei consigli già decisi. Riceve una **lista consentita** costruita per nome (`ai_payload`):
`funnel`, `groups`, `consigli`. RAL, competenze, concorsi e minuti non partono mai: nei consigli sono segnaposto
(`{ral}`, `{competenze}`, `{concorsi}`) che si riempiono sul PC dopo la risposta. AI spenta, in errore o che cambia
fatti = testo a modello."""

import re
from datetime import datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session

from searchjob.ai.runner import AllModelsFailed, run_role
from searchjob.insights.experiments import catalog, counts
from searchjob.insights.metrics import GroupRate, outcome, sent_applications, soglie
from searchjob.insights.report import AndamentoReport
from searchjob.insights.stats import decide
from searchjob.settings.service import get_settings

FINDERS = ("manual", "osm", "places", "web")  # i soli nomi che possono seguire «spontanea ·»
COMPARED = (("canale", "Canale"), ("fonte", "Fonte"), ("voto", "Fascia di voto"))
PLACEHOLDER = re.compile(r"\{(?:ral|competenze|concorsi)\}")
NAME = re.compile(r"«[^»]*»")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


class Consiglio(BaseModel):
    key: str
    text: str  # con i segnaposto ancora da riempire


def _source_key(key: str) -> str:
    if not key.startswith("spontanea"):
        return key
    return key if key.removeprefix("spontanea · ") in FINDERS else "spontanea"


def _pct(value: float) -> str:
    return f"{round(value * 100)}%"


def _compare_group(by: str, label: str, rates: list[GroupRate]) -> Consiglio | None:
    rules = soglie()
    if not rates:
        return None
    rates = [r for r in rates if r.key != "n.d."]  # annunci senza punteggio: non sono un gruppo da confrontare
    if not rates:
        return None
    enough = [r for r in rates if r.n >= rules["min_n"]]
    if len(enough) < 2:
        sizes = sorted((r.n for r in rates), reverse=True)
        n = sizes[1] if len(sizes) > 1 else 0  # il secondo lato è quello che manca
        return Consiglio(key=by, text=f"{label}: dati insufficienti ({n} su {rules['min_n']}) per confrontare.")
    worst = min(enough, key=lambda r: r.any_rate)
    others = [r for r in enough if r is not worst]
    average = sum(r.any_rate * r.n for r in others) / sum(r.n for r in others)
    if (average - worst.any_rate) * 100 < rules["canale_punti"]:
        return None
    name = _source_key(worst.key) if by == "fonte" else worst.key
    return Consiglio(key=by, text=f"{label} «{name}»: risposte al {_pct(worst.any_rate)} contro il {_pct(average)} "
                                  "degli altri. Punta di più sugli altri.")


def _variants(session: Session, profile: Any, now: datetime) -> list[Consiglio]:
    cfg = get_settings(session)
    out = []
    for exp in catalog():
        c = counts(session, profile, exp.key, now)
        smallest = min(c["A"][1], c["B"][1])
        if not c["A"][1] + c["B"][1]:
            continue
        verdict = decide(c["A"], c["B"], cfg.exp_min_n, cfg.exp_threshold / 100, cfg.exp_cap)
        if verdict == "insufficient":
            text = f"{exp.nome}: dati insufficienti ({smallest} su {cfg.exp_min_n})."
        elif verdict.startswith("winner:"):
            text = f"{exp.nome}: va meglio «{exp.variants[verdict[-1]].label}»."
        else:
            continue
        out.append(Consiglio(key="variante", text=text))
    return out


def _waiting(session: Session, profile: Any, now: datetime) -> Consiglio | None:
    from searchjob.insights.metrics import quartiles

    apps = sent_applications(session, profile, None, now)
    results = [(a, outcome(session, a, now)) for a in apps]
    _, p75 = quartiles([r.reply_days for _, r in results if r.reply_days is not None])
    if p75 is None:
        return None
    late = sum(1 for a, r in results if not r.replied and a.status == "inviata" and a.sent_at is not None
               and now - (a.sent_at if a.sent_at.tzinfo else a.sent_at.replace(tzinfo=now.tzinfo)) > timedelta(days=p75))
    if not late:
        return None
    return Consiglio(key="tempi", text=f"{late} candidature aspettano da più di {p75:g} giorni, oltre la finestra "
                                       "tipica delle risposte: valuta un sollecito.")


def advise(session: Session, profile: Any, report: AndamentoReport) -> list[Consiglio]:
    rules = soglie()
    out = [c for by, label in COMPARED if (c := _compare_group(by, label, report.groups.get(by, [])))]
    out += _variants(session, profile, report.end)
    if waiting := _waiting(session, profile, report.end):
        out.append(waiting)
    sent = next((s.count for s in report.funnel.steps if s.key == "candidati"), 0)
    if sent >= rules["benchmark_min_invii"]:
        out.append(Consiglio(key="confronto_esterno", text=rules["benchmark"]))
    if report.pay.items:
        out.append(Consiglio(key="stipendio", text="Stipendio offerto: {ral}."))
    if report.skills.items:
        out.append(Consiglio(key="competenze", text="Competenze più richieste che ti mancano: {competenze}."))
    if report.concorsi.items:
        out.append(Consiglio(key="concorsi", text="Concorsi adatti a te con la scadenza più vicina: {concorsi}."))
    return out


def _euro(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".") + " €"


def _values(report: AndamentoReport) -> dict[str, str]:
    pay = []
    for row in report.pay.items:
        ref = row.reference
        pay.append(f"RAL {_euro(row.ral)}" + (
            f" (riferimento Eurostat {ref.year}, {ref.label}: {_euro(ref.gross_year)})" if ref else ""))
    contests = [c.title + (f" (entro il {c.deadline:%d/%m/%Y})" if c.deadline else "") for c in report.concorsi.items]
    return {"{ral}": "; ".join(pay),
            "{competenze}": ", ".join(f"{s.label} ({s.count} annunci)" for s in report.skills.items),
            "{concorsi}": "; ".join(contests)}


def fill(text: str, report: AndamentoReport) -> str:
    values = _values(report)
    return PLACEHOLDER.sub(lambda m: values[m[0]], text)  # un solo passaggio: i valori non si rileggono


def ai_payload(report: AndamentoReport, consigli: list[Consiglio]) -> dict[str, Any]:
    """La lista consentita: ogni campo è scritto per nome, un campo nuovo del rapporto non parte da sé."""
    return {
        "compito": "andamento",
        "funnel": [{"passo": s.key, "numero": s.count} for s in report.funnel.steps],
        "groups": {by: [{"gruppo": _source_key(r.key) if by == "fonte" else r.key, "n": r.n, "risposta": r.any_rate,
                         "positiva": r.positive_rate, "colloquio": r.interview_rate} for r in rates]
                   for by, rates in report.groups.items()},
        "consigli": [c.text for c in consigli],
    }


def _faithful(source: str, written: str) -> bool:
    """Stessi segnaposto, stessi nomi tra «…» nello stesso ordine e nessun numero che nella riga decisa non c'era."""
    return (sorted(PLACEHOLDER.findall(source)) == sorted(PLACEHOLDER.findall(written))
            and NAME.findall(source) == NAME.findall(written)
            and set(NUMBER.findall(written)) <= set(NUMBER.findall(source)))


def write(session: Session, profile: Any, report: AndamentoReport, consigli: list[Consiglio]) -> tuple[list[str], bool]:
    """Testo dei consigli già riempito, e se l'ha scritto l'AI. Senza consigli nessuna chiamata."""
    templates = [c.text for c in consigli]
    if not templates:
        return [], False
    profile_id = profile.id
    try:
        out = run_role("assistente", ai_payload(report, consigli), profile_id=profile_id, session=session,
                       skills=["andamento"])
    except AllModelsFailed:
        return [fill(t, report) for t in templates], False
    lines = [line.strip().lstrip("-•").strip() for line in str(out.get("risposta") or "").splitlines()]
    lines = [line for line in lines if line]
    if len(lines) != len(templates) or not all(map(_faithful, templates, lines, strict=True)):
        return [fill(t, report) for t in templates], False
    return [fill(t, report) for t in lines], True
