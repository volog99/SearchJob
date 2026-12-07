"""Interfaccia pubblica del CV: PDF da HTML e verifica di fedeltà. Gli altri moduli importano da qui."""

from searchjob.cv.claims import sentences
from searchjob.cv.fidelity import (
    FidelityError,
    check_fidelity,
    experience_years,
    facts_beyond,
    provenance,
    unsupported,
)
from searchjob.cv.render import html_to_pdf, pdf_has_text

__all__ = ["FidelityError", "check_fidelity", "experience_years", "facts_beyond", "html_to_pdf", "pdf_has_text",
           "provenance", "sentences", "unsupported"]
