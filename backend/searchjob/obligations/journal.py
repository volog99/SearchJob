"""Registro delle attività di ricerca (spec Obblighi §3): da mostrare al Centro per l'impiego, solo su richiesta.

Formato non ufficiale (non esiste un modello nazionale): data, tipo, azienda o ente, canale, esito."""

import csv
import html
import io
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.applications import outside_channel_label
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core import clock
from searchjob.courses.models import CourseTaken
from searchjob.jobs.models import Job, JobMatch
from searchjob.obligations.models import ObligationDone, Summons
from searchjob.obligations.rules import load_rules

HEADERS = ["Data", "Tipo", "Azienda o ente", "Canale", "Esito", "Link"]
NOTICE = "Formato non ufficiale, preparato con SearchJob"
_STATUS = {"inviata": "inviata", "risposta": "risposta ricevuta", "colloquio": "colloquio", "offerta": "offerta",
           "rifiutata": "non selezionato", "ritirata": "ritirata"}


_INTERVIEW = {"bene": "andato bene", "cosi_cosi": "così così", "male": "andato male"}


class JournalRow(BaseModel):
    day: date
    kind: str
    who: str
    channel: str
    outcome: str
    link: str | None = None


def _day(value: datetime | None) -> date | None:
    if value is None:
        return None
    return clock.today_rome(value if value.tzinfo else value.replace(tzinfo=UTC))


_REPLY = {"risposta_rifiuto": "non selezionato", "risposta_colloquio": "invito al colloquio",
          "risposta_documenti": "richiesta di informazioni o documenti", "risposta_conferma": "conferma di ricezione",
          "risposta_altro": "risposta"}


def journal(session: Session, profile: Any, start: date, end: date, saved_jobs: bool = False) -> list[JournalRow]:
    """`saved_jobs`: anche gli annunci salvati (interruttore, spento nel PDF per il Centro per l'impiego)."""
    rows: list[JournalRow] = []
    apps = session.exec(select(Application).where(Application.profile_id == profile.id)).all()
    jobs = {j.id: j for j in session.exec(select(Job).where(col(Job.id).in_([a.job_id for a in apps])))} if apps else {}
    offer_at: dict[uuid.UUID, datetime] = {}  # giorno del passaggio a «offerta» (l'ultimo, se cambia più volte)
    for ev in session.exec(select(ApplicationEvent).where(
            col(ApplicationEvent.application_id).in_([a.id for a in apps]), ApplicationEvent.kind == "stato_manuale",
            ApplicationEvent.detail == "offerta").order_by(col(ApplicationEvent.created_at))).all() if apps else []:
        offer_at[ev.application_id] = ev.created_at
    for a in apps:
        data = (jobs[a.job_id].data if a.job_id in jobs else None) or {}
        who = data.get("company") or data.get("title") or "Azienda non indicata"
        if (d := _day(a.sent_at)) and start <= d <= end:
            if label := outside_channel_label(a.channel):  # fatta fuori da SearchJob, segnata dall'utente
                rows.append(JournalRow(day=d, kind="Candidatura fatta fuori", who=who, channel=label,
                                       outcome="segnata da te", link=data.get("url")))
            else:
                kind = "Candidatura spontanea" if a.kind == "spontaneous" else "Candidatura"
                rows.append(JournalRow(day=d, kind=kind, who=who, channel={"email": "email", "form": "modulo online"}.get(
                    a.channel, a.channel), outcome=_STATUS.get(a.status, a.status), link=data.get("url")))
        if (d := _day(a.followup_sent_at)) and start <= d <= end:
            rows.append(JournalRow(day=d, kind="Sollecito", who=who, channel="email", outcome="inviato",
                                   link=data.get("url")))
        if (d := _day(a.interview_at)) and start <= d <= end:
            rows.append(JournalRow(day=d, kind="Colloquio", who=who, channel=a.interview_location or "—",
                                   outcome=_INTERVIEW.get(a.interview_outcome or "", "fissato")))
        if a.status == "offerta" and (d := _day(offer_at.get(a.id) or a.updated_at)) and start <= d <= end:
            rows.append(JournalRow(day=d, kind="Offerta", who=who, channel="—", outcome="ricevuta, da valutare",
                                   link=data.get("url")))
    by_app = {a.id: a for a in apps}
    events = session.exec(select(ApplicationEvent).where(col(ApplicationEvent.application_id).in_(list(by_app)),
                                                         col(ApplicationEvent.kind).in_(list(_REPLY)))).all() if apps else []
    for e in events:  # risposte delle aziende (lette dalle email)
        if (d := _day(e.created_at)) and start <= d <= end:
            data = (jobs[by_app[e.application_id].job_id].data if by_app[e.application_id].job_id in jobs else None) or {}
            rows.append(JournalRow(day=d, kind="Risposta", who=data.get("company") or data.get("title") or
                                   "Azienda non indicata", channel="email", outcome=_REPLY[e.kind], link=data.get("url")))
    for job in session.exec(select(Job).where(Job.profile_id == profile.id, Job.source == "manuale")):
        if (d := _day(job.created_at)) and start <= d <= end:  # annuncio che l'utente ha aggiunto a mano
            data = job.data or {}
            rows.append(JournalRow(day=d, kind="Annuncio aggiunto a mano", who=data.get("company")
                                   or data.get("title") or "Azienda non indicata", channel="inserimento a mano",
                                   outcome="aggiunto", link=data.get("url") or job.url))
    if saved_jobs:
        for match, job in session.exec(select(JobMatch, Job).where(JobMatch.profile_id == profile.id,
                                                                   JobMatch.job_id == Job.id,
                                                                   JobMatch.status == "salvato")).all():
            if (d := _day(match.saved_at)) and start <= d <= end:
                data = job.data or {}
                rows.append(JournalRow(day=d, kind="Annuncio salvato", who=data.get("company") or data.get("title")
                                       or "Azienda non indicata", channel=job.source, outcome="salvato",
                                       link=data.get("url") or job.url))
    for c in session.exec(select(CourseTaken).where(CourseTaken.profile_id == profile.id)):
        d = c.started_on or _day(c.created_at)
        if d and start <= d <= end:
            rows.append(JournalRow(day=d, kind="Corso", who=c.title, channel="formazione",
                                   outcome="seguito" + (f" ({c.certificate})" if c.certificate else ""), link=c.url))
    for s in session.exec(select(Summons).where(Summons.profile_id == profile.id)):
        d = _day(s.at)
        if d and start <= d <= end:
            rows.append(JournalRow(day=d, kind="Convocazione", who=s.place or "Centro per l'impiego", channel="in sede",
                                   outcome="presente" if s.done else "programmata"))
    titles = {(k, r["chiave"]): r["titolo"] for k, rules in load_rules().items() for r in rules}
    for o in session.exec(select(ObligationDone).where(ObligationDone.profile_id == profile.id)):
        if start <= o.done_on <= end:
            rows.append(JournalRow(day=o.done_on, kind="Obbligo", who=titles.get((o.kind, o.key), o.key),
                                   channel=o.kind.upper(), outcome="fatto"))
    return sorted(rows, key=lambda r: r.day, reverse=True)


def _safe(value: str) -> str:
    """Niente formule quando il CSV si apre in Excel."""
    return "'" + value if value[:1] in ("=", "+", "-", "@") else value


def export_csv(rows: list[JournalRow], name: str, start: date, end: date) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    writer.writerow([f"Registro delle attività di ricerca di {name or '—'}",
                     f"dal {start:%d/%m/%Y} al {end:%d/%m/%Y}", NOTICE])
    writer.writerow(HEADERS)
    for r in rows:
        writer.writerow([r.day.strftime("%d/%m/%Y"), *(_safe(v) for v in (r.kind, r.who, r.channel, r.outcome)),
                         r.link or ""])
    return out.getvalue().encode("utf-8-sig")


def export_html(rows: list[JournalRow], name: str, start: date, end: date) -> str:
    e = html.escape
    body = "".join(f"<tr><td>{r.day:%d/%m/%Y}</td><td>{e(r.kind)}</td><td>{e(r.who)}</td><td>{e(r.channel)}</td>"
                   f"<td>{e(r.outcome)}</td></tr>" for r in rows) or '<tr><td colspan="5">Nessuna attività</td></tr>'
    return (f'<!doctype html><html lang="it"><head><meta charset="utf-8"><style>body{{font:11pt sans-serif;margin:24px}}'
            f"table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #999;padding:4px;text-align:left}}"
            f"</style></head><body><h1>Registro delle attività di ricerca</h1><p>{e(name or '—')} · dal "
            f"{start:%d/%m/%Y} al {end:%d/%m/%Y}</p><p><small>{NOTICE}</small></p><table><tr>"
            + "".join(f"<th>{h}</th>" for h in HEADERS[:5]) + f"</tr>{body}</table></body></html>")


def default_period(today: date | None = None) -> tuple[date, date]:
    """Ultimo mese (predefinito del registro)."""
    today = today or clock.today_rome()
    return today - timedelta(days=30), today
