# ruff: noqa: ARG001  (le sorgenti hanno tutte la stessa firma, anche se non usano ogni argomento)
"""Centro «Avvisi» (F49): un solo elenco calcolato «Da fare tu» più le notizie non lette, al posto di Attività,
Da sistemare e campanella. Nessuna tabella nuova: ogni sorgente è una funzione piccola e indipendente; se una
fallisce (o è vuota) le altre restano. Sola lettura, nessuna chiamata AI."""

import logging
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.agent_errors import service as agent_errors
from searchjob.applications.models import Application
from searchjob.connectors.models import Connector
from searchjob.dashboard.service import TodoItem, _todo
from searchjob.notifications.models import Notification
from searchjob.notifications.service import outside_title, shown_by_system
from searchjob.profiles import pending_proposals

log = logging.getLogger("searchjob")
NEWS = 20

# gruppo mostrato per ogni tipo di voce della dashboard
GROUPS = {"fonte": "Fonti e chiavi", "chiave": "Fonti e chiavi", "riserva": "Intelligenza artificiale",
          "intervento": "Candidature", "da_inviare": "Candidature", "sollecito": "Candidature",
          "colloquio": "Candidature", "obbligo": "Scadenze", "scadenza": "Scadenze", "promemoria": "Persone",
          "risentirsi": "Persone", "agenzia": "Persone"}


class Avviso(BaseModel):
    kind: str
    group: str
    title: str
    link: str


class Notizia(BaseModel):
    id: str
    kind: str
    title: str
    body: str | None = None
    link: str | None = None
    read: bool
    created_at: datetime
    system: bool = False  # già mostrata dal sistema operativo: il browser non la ripete (T5)
    outside_title: str = ""  # titolo per le notifiche del browser: vero solo per i tipi sicuri


class AvvisiOut(BaseModel):
    da_fare: list[Avviso]
    notizie: list[Notizia]
    non_lette: int


def _dalla_dashboard(session: Session, profile: Any, admin: bool, now: datetime) -> list[Avviso]:
    apps = list(session.exec(select(Application).where(Application.profile_id == profile.id)))
    items: list[TodoItem] = _todo(session, profile, apps, now, admin)
    return [Avviso(kind=i.kind, group=GROUPS.get(i.kind, "Altro"), title=i.text, link=i.link) for i in items]


def _fatti(session: Session, profile: Any, admin: bool, now: datetime) -> list[Avviso]:
    n = pending_proposals(session, profile.id)
    if not n:
        return []
    title = "Un fatto letto dai documenti aspetta la tua conferma" if n == 1 else f"{n} fatti letti dai documenti aspettano la tua conferma"
    return [Avviso(kind="fatti", group="Profilo", title=title, link="/profilo")]


def _impara_sito(session: Session, profile: Any, admin: bool, now: datetime) -> list[Avviso]:
    """«Impara un sito» (F56, voce 20): una voce per ogni fonte che aspetta una risposta o un'anteprima da confermare.
    Risposta data o apprendimento finito: la voce sparisce da sola, come il numero su Fonti."""
    from searchjob.jobs import learning_attention

    return [Avviso(kind="impara_sito", group="Fonti e chiavi",
                   title=f"«{name}»: " + ("un'anteprima da confermare" if preview else "una domanda per te"),
                   link="/annunci?scheda=fonti")
            for name, preview in learning_attention(session, profile.id)]


def _connettori(session: Session, profile: Any, admin: bool, now: datetime) -> list[Avviso]:
    rows = session.exec(select(Connector).where(Connector.owner_id == profile.owner_id, Connector.enabled,
                                                Connector.status == "errore")).all()
    return [Avviso(kind="connettore", group="Collegamenti", title=f"Il collegamento «{c.name}» non risponde",
                   link="/collegamenti") for c in rows]


def _errori_agenti(session: Session, profile: Any, admin: bool, now: datetime) -> list[Avviso]:
    if not admin:  # come la riserva AI nel «da fare»: gli errori degli agenti li vede solo l'amministratore
        return []
    n = agent_errors.open_serious(session)
    if not n:
        return []
    title = "Un errore grave degli agenti AI è aperto" if n == 1 else f"{n} errori gravi degli agenti AI sono aperti"
    return [Avviso(kind="errori_agenti", group="Intelligenza artificiale", title=title, link="/errori")]


def _news(session: Session, profile: Any) -> tuple[list[Notizia], int]:
    rows = session.exec(select(Notification).where(Notification.profile_id == profile.id)
                        .order_by(col(Notification.read), col(Notification.created_at).desc()).limit(NEWS)).all()
    unread = len(session.exec(select(Notification.id).where(Notification.profile_id == profile.id,
                                                             Notification.read == False)).all())  # noqa: E712
    return [Notizia(id=str(n.id), kind=n.kind, title=n.title, body=n.body, link=n.link, read=n.read,
                    created_at=n.created_at, system=shown_by_system(n.id), outside_title=outside_title(n.kind, n.title))
            for n in rows], unread


def avvisi(session: Session, profile: Any, *, admin: bool, now: datetime | None = None) -> AvvisiOut:
    now = now or datetime.now(UTC)
    todo: list[Avviso] = []
    for source in (_dalla_dashboard, _fatti, _connettori, _errori_agenti, _impara_sito):
        try:
            todo += source(session, profile, admin, now)
        except Exception:  # noqa: BLE001 - una sorgente guasta non nasconde le altre
            log.exception("avvisi: sorgente %s non letta", source.__name__)
            session.rollback()
    news, unread = _news(session, profile)
    return AvvisiOut(da_fare=todo, notizie=news, non_lette=unread)
