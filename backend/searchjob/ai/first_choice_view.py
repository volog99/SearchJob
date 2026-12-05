"""Cosa si mostra per la scelta iniziale (spec Provider AI liberi §6): opzioni per ruolo e notifica una volta sola.

Solo per il superuser: `PUT /roles/{role}` è dell'amministratore, un utente normale non deve restare con una scelta
che non può fare.
"""

import time
import uuid

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.ai import first_choice, preferred, roles, runner, subscription
from searchjob.ai.models import AiSettings, ProviderConnection, RoleSetting
from searchjob.ai.recommend import recommend
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.notifications.service import notify
from searchjob.profiles.models import Profile

KIND = "scelta_ai"
LINK = "/settings/ai"
TITLE = "Scegli con quale AI leggere foto e siti"
BODY = ("Ora la lettura di foto e siti può usare anche un'AI in cloud, con i dati pseudonimizzati. "
        "Finché non scegli resta sul PC.")


class FirstChoiceOption(BaseModel):
    connection_id: uuid.UUID
    connection_label: str
    provider: str
    model: str
    local: bool  # «sul PC»; altrimenti «cloud, pseudonimizzato»


class FirstChoiceOut(BaseModel):
    role: str
    label: str
    functions: str
    chosen: bool
    recommended: FirstChoiceOption | None
    options: list[FirstChoiceOption]


def _options(spec: roles.RoleSpec, conns: list[ProviderConnection]) -> list[FirstChoiceOption]:
    out = [FirstChoiceOption(connection_id=c.id, connection_label=c.label, provider=c.provider, model=m.id,
                             local=runner.is_local(c))
           for c in conns for m in runner.catalog_for(c)
           if m.serves(spec.name) and (not spec.requirements.vision or m.vision)]
    return sorted(out, key=lambda o: not o.local)  # prima i modelli sul PC (ordinamento stabile)


def _recommended(session: Session, spec: roles.RoleSpec, options: list[FirstChoiceOption],
                 conns: list[ProviderConnection]) -> FirstChoiceOption | None:
    """Il predefinito installato del ruolo; poi il modello locale se c'è, altrimenti il consigliato del ruolo."""
    ready = {c.id for c in preferred.connections(session, spec.name, conns)}
    for o in options:
        if o.model == preferred.PREFERRED.get(spec.name) and o.connection_id in ready:
            return o
    if not options or options[0].local:
        return options[0] if options else None
    level = spec.requirements.level or (session.get(AiSettings, 1) or AiSettings()).level
    best = recommend(spec.requirements, [i for o in options if (i := runner.model_info(o.model))],
                     level).best  # type: ignore[arg-type]
    return next((o for o in options if best and o.model == best.id), options[0])


def entries(session: Session, user: User) -> list[FirstChoiceOut]:
    """Vuota per chi non è superuser e quando non c'è nessun modello collegato da scegliere."""
    if not user.is_superuser:
        return []
    conns = [c for c in session.exec(select(ProviderConnection)).all() if subscription.allowed(c, user.id)]
    out = []
    for role in first_choice.FREED_ROLES:
        spec = roles.load_role(role, runner.ROLES_DIR)
        options = _options(spec, conns)
        if options:
            out.append(FirstChoiceOut(role=role, label=spec.label, functions=first_choice.FUNCTIONS[role],
                                      chosen=not first_choice.is_pending(session.get(RoleSetting, role)),
                                      recommended=_recommended(session, spec, options, conns), options=options))
    return out


def _admins(session: Session) -> list[tuple[Profile, User]]:
    query = select(Profile, User).join(User, col(User.id) == Profile.owner_id).where(col(User.is_superuser).is_(True))
    return list(session.exec(query).all())


def notify_once(session: Session) -> bool:
    """Una notifica per profilo dell'amministratore, mai ripetuta (non solo nelle 24 ore della deduplica).
    True quando non c'è più nulla da fare (avvisati tutti); False se non c'è niente da chiedere o nessun profilo.

    «Mai ripetuta» si legge dalla notifica salvata: se l'utente la cancella, al prossimo giro del worker (dopo un
    riavvio, perché `poll` si ferma al primo True) torna una volta. Con l'evento `scelta_ai` spento in Impostazioni →
    Notifiche `notify` non scrive nulla e conta come fatto: nessuna notifica, la scheda in Impostazioni → AI resta."""
    admins = _admins(session)
    if not admins:
        return False
    done = True
    for profile, user in admins:
        if not any(not e.chosen for e in entries(session, user)):
            done = False
            continue
        sent = session.exec(select(Notification.id).where(Notification.profile_id == profile.id,
                                                           Notification.kind == KIND, Notification.link == LINK)).first()
        if sent is None:
            notify(session, profile.id, KIND, TITLE, BODY, link=LINK)
    return done


_done = False
_last_check = 0.0
EVERY = 600.0  # secondi: la notifica non ha fretta, il worker resta leggero


def poll() -> None:
    """Dal worker, finché gli amministratori non sono stati avvisati (poi più nulla fino al riavvio)."""
    global _done, _last_check
    if _done or (_last_check and time.monotonic() - _last_check < EVERY):
        return
    _last_check = time.monotonic()
    from searchjob.core.db import engine

    with Session(engine) as session:
        _done = notify_once(session)


if settings.SCHEDULE_SEARCH:
    tasks.register_periodic(poll)
