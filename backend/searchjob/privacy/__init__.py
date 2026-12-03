"""Interfaccia pubblica della privacy: pulizia dei testi esterni. Gli altri moduli importano da qui."""

from searchjob.privacy.sanitize import sanitize_external, strip_hidden

__all__ = ["sanitize_external", "strip_hidden"]
