"""Commento settimanale dell'Assistente sui risultati (spec Analisi dei risultati §6).

Stesso schema dei consigli di «Andamento» (spec funzioni prima del collaudo §2.9): le osservazioni le decidono le
regole di `advice.py`, l'AI le riscrive soltanto, con la stessa lista consentita. Una chiamata a settimana, dal
riepilogo; senza provider, senza candidature concluse o con il commento spento non si scrive nulla."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session

from searchjob.insights import advice
from searchjob.insights.report import digest_report
from searchjob.settings.service import get_settings

PERIOD = timedelta(days=90)
# RAL, competenze e concorsi stanno nella pagina «Andamento», non nel riepilogo (che può partire per email)
PAGE_ONLY = ("stipendio", "competenze", "concorsi")


def weekly_comment(session: Session, profile: Any) -> list[str] | None:
    if not get_settings(session).ai_weekly_comment:
        return None
    now = datetime.now(UTC)
    data = digest_report(session, profile, now - PERIOD, now)
    if not any(data.groups.values()):
        return None
    found = [c for c in advice.advise(session, profile, data) if c.key not in PAGE_ONLY]
    lines, from_ai = advice.write(session, profile, data, found[:3])
    return lines if from_ai else None
