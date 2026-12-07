"""Interfaccia pubblica della privacy: pseudonimizzazione, pulizia dei testi esterni e politica «dove può andare
questo dato» (`route`) con le conferme monouso. Gli altri moduli importano da qui."""

from searchjob.privacy import consent_tokens
from searchjob.privacy.consent_tokens import give as give_consents
from searchjob.privacy.consent_tokens import take as take_consents
from searchjob.privacy.destination import (
    IDENTITY,
    IMAGES,
    Consent,
    Data,
    Route,
    Verdict,
    route,
    strip_mrz,
)
from searchjob.privacy.identity_fields import strip_identity
from searchjob.privacy.pseudonymize import PiiMap, pseudonymize
from searchjob.privacy.recognizers import piva_valid
from searchjob.privacy.sanitize import sanitize_external, strip_hidden

__all__ = ["IDENTITY", "IMAGES", "Consent", "Data", "PiiMap", "Route", "Verdict", "consent_tokens", "give_consents",
           "piva_valid", "pseudonymize", "route", "sanitize_external", "strip_hidden", "strip_identity", "strip_mrz",
           "take_consents"]
