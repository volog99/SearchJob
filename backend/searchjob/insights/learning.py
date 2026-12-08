"""Apprendimento della soglia di «Da solo» (spec dell'invio automatico §7, scelta 2A): in locale, senza token.

Dopo almeno 30 esiti chiusi (risposta, o 30 giorni di silenzio) di candidature inviate dopo l'ultimo cambio del voto
minimo, il voto si sposta di 1, sempre tra 7 e 9. Sale se i voti sopra la soglia rispondono meglio di quelli alla
soglia (stessa probabilità richiesta agli esperimenti); scende se quelli alla soglia vanno almeno altrettanto bene.
Il tetto del giorno non lo tocca mai. Ogni spostamento va nel registro delle modifiche con il motivo."""

from datetime import UTC, datetime

from sqlmodel import Session, col, select

from searchjob.applications.models import Application
from searchjob.insights.metrics import outcome
from searchjob.insights.stats import prob_better
from searchjob.jobs import vote_from_score
from searchjob.jobs.models import JobMatch
from searchjob.settings.models import SettingChange
from searchjob.settings.service import get_settings, update_settings

MIN_CLOSED = 30
MIN_SIDE = 10  # esiti per parte (alla soglia e sopra): con meno il confronto non dice nulla
MIN_POSITIVE = 3  # per scendere: risposte positive alla soglia
LOWEST, HIGHEST = 7, 9


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _closed(session: Session, since: datetime | None, now: datetime) -> list[tuple[int, bool]]:
    """(voto, risposta positiva) degli esiti chiusi di tutti i profili: l'impostazione è una sola."""
    rows = session.exec(select(Application, JobMatch.score)
                        .join(JobMatch, col(JobMatch.job_id) == col(Application.job_id))
                        .where(Application.sent_at != None, Application.kind == "job",  # noqa: E711
                               col(Application.channel).not_like("fuori:%"))).all()
    out = []
    for app, score in rows:
        if since is not None and _aware(app.sent_at) <= since:  # type: ignore[arg-type]
            continue
        result = outcome(session, app, now)
        if result.counted:
            out.append((vote_from_score(score), result.positive))
    return out


def tune_min_vote(session: Session, *, now: datetime | None = None) -> int | None:
    """Il voto minimo nuovo se si è spostato, altrimenti `None`."""
    now = now or datetime.now(UTC)
    cfg = get_settings(session)
    current = cfg.auto_apply_min_vote
    if not LOWEST <= current <= HIGHEST:
        return None  # scelta del capo fuori dai limiti dell'apprendimento: non si tocca
    last = session.exec(select(SettingChange.at).where(SettingChange.key == "auto_apply_min_vote")
                        .order_by(col(SettingChange.at).desc())).first()
    rows = _closed(session, _aware(last) if last else None, now)
    if len(rows) < MIN_CLOSED:
        return None
    floor = [positive for vote, positive in rows if vote == current]
    above = [positive for vote, positive in rows if vote > current]
    if len(floor) < MIN_SIDE or len(above) < MIN_SIDE:
        return None
    a, b = (sum(floor), len(floor)), (sum(above), len(above))
    if prob_better(a, b) >= cfg.exp_threshold / 100:
        new = current + 1
    elif a[0] >= MIN_POSITIVE and a[0] * b[1] >= b[0] * a[1]:
        new = current - 1
    else:
        return None
    low, high = cfg.auto_learn_min_vote, cfg.auto_learn_max_vote  # i limiti scelti dal capo, dentro 7–9
    if not max(low, LOWEST) <= new <= min(high, HIGHEST):
        return None
    reason = (f"Risposte positive: {a[0]} su {a[1]} con voto {current}, {b[0]} su {b[1]} con voto più alto "
              f"({len(rows)} esiti chiusi)")
    update_settings(session, {"auto_apply_min_vote": new}, reason=reason)
    return new
