"""Candidature: l'interfaccia per gli altri moduli."""

from typing import Any

from sqlmodel import Session


def auto_cap_reached(session: Session) -> bool:
    """Il tetto mensile della spesa AI automatica è raggiunto?"""
    from searchjob.applications import profile_letter  # solo qui

    return profile_letter.cap_reached(session)


def outside_channel_label(channel: str) -> str | None:
    """Nome italiano del canale di una candidatura fatta fuori da SearchJob (passaparola, agenzia…); None per le altre."""
    from searchjob.applications import outside  # solo qui

    return outside.channel_label(channel)


def export_after_run(session: Session, profile_id: Any) -> None:
    """Dopo una ricerca: se «Esporta dopo ogni giro» è acceso, riscrive il file delle candidature."""
    from searchjob.applications import export  # solo qui

    export.after_run(session, profile_id)


def remove_exports(session: Session) -> None:
    """«Esporta dopo ogni giro» spento: cancella i file scritti da sé."""
    from searchjob.applications import export  # solo qui

    export.remove_files(session)


def export_blocked() -> bool:
    """La cartella dei dati è sincronizzata: l'esportazione automatica non scrive."""
    from searchjob.applications import export  # solo qui

    return export.blocked()


def schedule_auto_prepare(profile_id: Any) -> None:
    """«Da solo» acceso: dopo una ricerca si accoda il lavoro che prepara e invia le migliori candidature."""
    from searchjob.applications import auto_apply  # solo qui

    auto_apply.schedule(profile_id)
