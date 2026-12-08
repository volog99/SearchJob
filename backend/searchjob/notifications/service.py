import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.notifications import system
from searchjob.notifications.models import Notification
from searchjob.settings.service import get_settings

DEDUP = timedelta(hours=24)
SYSTEM_BODY = "Dettagli in SearchJob, negli «Avvisi» in alto."
# Fuori dall'app (sistema e browser) il titolo vero solo per questi tipi: annuncio, azienda e ora. Gli altri possono
# avere nomi di file, oggetti di email o il sostegno al reddito: fuori va il titolo generico (T5).
SAFE_TITLE = {"colloquio", "scadenza", "sopra_soglia", "candidatura_inviata"}
PRIORITY = {"colloquio"}  # passa il tetto di avvisi al minuto (le scadenze si riassumono, reminders.py)
OUTSIDE_LABELS = {
    "sopra_soglia": "Un annuncio sopra la soglia", "documento": "Un documento analizzato",
    "risposta": "Una risposta da un'azienda", "colloquio": "Un colloquio in arrivo",
    "scadenza": "Un annuncio in scadenza", "obbligo": "Una scadenza da ricordare",
    "sollecito": "Un sollecito da fare", "serve_intervento": "Una candidatura ha bisogno di te",
    "pronta": "Un modulo pronto da confermare", "candidatura_inviata": "Candidatura inviata",
    "azione_fallita": "Un'azione non è riuscita", "riepilogo": "Il riepilogo della settimana",
    "andamento": "Come va la ricerca (ogni 14 giorni)",
    "sfl": "Un promemoria da confermare", "scelta_ai": "Scegli con quale AI leggere foto e siti",
    "chiave": "Una chiave API non è valida", "modello_muto": "Il modello AI sul PC non risponde",
    "ricerca_errori": "Ricerca finita con errori", "fonte_non_risponde": "Una fonte non risponde", "verifica_sito": "Serve il tuo aiuto su un sito",
    "tetto_spesa": "Budget AI del mese quasi finito", "manutenzione": "Manutenzione del database",
}


def outside_title(kind: str, title: str) -> str:
    """Titolo per il sistema e il browser: quello vero solo per i tipi sicuri, altrimenti generico."""
    return title if kind in SAFE_TITLE else OUTSIDE_LABELS.get(kind, "Un avviso nuovo in SearchJob")


def shown_by_system(note_id: Any) -> bool:
    """Il sistema ha già mostrato questa notifica: il browser non la ripete."""
    return system.was_shown(note_id)


def _on_this_pc(session: Session, multi_user: bool, profile_id: uuid.UUID) -> bool:
    """Con «Più utenti» il PC è del proprietario (FIRST_SUPERUSER): gli avvisi degli altri restano nell'app."""
    if not multi_user:
        return True
    from searchjob.models import User
    from searchjob.profiles.models import Profile

    profile = session.get(Profile, profile_id)
    owner = session.get(User, profile.owner_id) if profile else None
    return owner is not None and owner.email.lower() == settings.FIRST_SUPERUSER.lower()


def notify(session: Session, profile_id: uuid.UUID, kind: str, title: str, body: str | None = None,
           link: str | None = None, *, to_system: bool = True) -> Notification | None:
    """Una notifica; la stessa (tipo + link + titolo) nelle ultime 24 ore non si ripete. `to_system=False`: solo in
    app e nel browser (chi ne crea tante insieme manda poi un avviso riassuntivo con `system_summary`).

    `None` se l'evento è spento in Impostazioni → Notifiche (evento assente = acceso). Una notifica nuova diventa
    anche un avviso del sistema operativo, se per quell'evento `sistema` non è spento (T5): con «in app» spento
    tacciono tutti i canali, perché sistema e browser ripetono la notifica salvata.
    """
    cfg = get_settings(session)
    event, multi_user = (cfg.notify_events or {}).get(kind), cfg.multi_user  # letti prima del commit
    if isinstance(event, dict) and event.get("app") is False:
        return None
    since = datetime.now(UTC) - DEDUP
    existing = session.exec(select(Notification).where(Notification.profile_id == profile_id, Notification.kind == kind,
                                                       Notification.link == link, Notification.title == title[:300],
                                                       Notification.created_at >= since)).first()
    if existing:
        return existing
    note = Notification(profile_id=profile_id, kind=kind, title=title[:300], body=body, link=link)
    session.add(note)
    session.commit()
    session.refresh(note)
    if to_system and to_system_on(event, session, multi_user, profile_id) and system.show(
            outside_title(kind, note.title), SYSTEM_BODY, link=note.link, priority=kind in PRIORITY):
        system.mark_shown(note.id)  # mai il testo: può essere un estratto di email o il riepilogo
    return note


def to_system_on(event: Any, session: Session, multi_user: bool, profile_id: uuid.UUID) -> bool:
    return not (isinstance(event, dict) and event.get("sistema") is False) and \
        _on_this_pc(session, multi_user, profile_id)


def system_summary(session: Session, profile_id: uuid.UUID, kind: str, title: str, link: str | None = None) -> bool:
    """Un solo avviso del sistema al posto di tanti (es. «Altri 13 annunci in scadenza»), con le stesse regole."""
    cfg = get_settings(session)
    event = (cfg.notify_events or {}).get(kind)
    if isinstance(event, dict) and event.get("app") is False:
        return False
    return to_system_on(event, session, cfg.multi_user, profile_id) and system.show(
        outside_title(kind, title), SYSTEM_BODY, link=link)
