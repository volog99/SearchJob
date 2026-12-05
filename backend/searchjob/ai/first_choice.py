"""Scelta iniziale del provider per le funzioni oggi solo locali (spec Provider AI liberi §6).

Solo lo stato, senza il runner (che lo importerà per `still_local`): «da scegliere» = `RoleSetting.chosen_at` vuoto,
non la riga assente, perché `reserve.mark` crea i `RoleSetting` da solo. Finché un ruolo è da scegliere resta il
comportamento di oggi (solo modelli sul PC).
"""

from datetime import UTC, datetime

from sqlmodel import Session

from searchjob.ai.models import RoleSetting

FREED_ROLES = ("lettore_foto", "estrattore")
FUNCTIONS = {
    "lettore_foto": "Lettura di foto e scansioni: documenti, locandine, PDF scansionati degli annunci",
    "estrattore": "Lettura dei siti con l'AI invece della ricetta",
}

Choice = tuple[str, object, str | None]  # modo, collegamento, modello


def is_pending(row: RoleSetting | None) -> bool:
    return row is None or row.chosen_at is None


def pending(session: Session) -> list[str]:
    """I ruoli liberati ancora da scegliere, nell'ordine di `FREED_ROLES`."""
    return [role for role in FREED_ROLES if is_pending(session.get(RoleSetting, role))]


def still_local(session: Session, role: str) -> bool:
    """Il ruolo deve restare sui modelli del PC: è liberato ma la scelta non è ancora fatta."""
    return role in FREED_ROLES and is_pending(session.get(RoleSetting, role))


# Ruoli che il runner tiene sul PC da sé finché manca la scelta: ogni funzione del Lettore di foto era solo locale.
# L'Estrattore no: era solo locale solo la lettura per sito, e la tiene `jobs.sources.extract_ai`; le sue altre
# letture usavano già il cloud e non devono tornare sul PC (spec §6, non regressione).
HELD_BY_RUNNER = ("lettore_foto",)


READS = {"lettore_foto": "le foto", "estrattore": "i siti"}


def held_on_pc(session: Session, role: str) -> bool:
    return role in HELD_BY_RUNNER and still_local(session, role)


def choose_first(role: str) -> str:
    """Il motivo quando solo un modello in cloud potrebbe leggere ma la scelta manca."""
    return (f"Scegli con quale AI leggere {READS.get(role, 'con questo ruolo')}: Impostazioni → AI. "
            "Finché non scegli si usa solo un modello AI sul PC")


def choice_of(row: RoleSetting) -> Choice:
    return row.mode, row.connection_id, row.model


def mark_chosen(row: RoleSetting) -> None:
    if row.role in FREED_ROLES:
        row.chosen_at = datetime.now(UTC)


def forget_if_changed(row: RoleSetting, before: Choice) -> None:
    """Un cambio di modello non scelto dall'utente per quel ruolo (configurazione, «Tutti al consigliato») riapre
    la scelta: il ruolo torna sul PC finché non si sceglie di nuovo."""
    if row.role in FREED_ROLES and choice_of(row) != before:
        row.chosen_at = None
