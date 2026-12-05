"""Candidature: l'interfaccia per gli altri moduli."""

from sqlmodel import Session


def auto_cap_reached(session: Session) -> bool:
    """Il tetto mensile della spesa AI automatica è raggiunto?"""
    from searchjob.applications import profile_letter  # solo qui

    return profile_letter.cap_reached(session)
