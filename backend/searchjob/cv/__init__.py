"""Interfaccia pubblica del CV: PDF da HTML e verifica di fedeltà. Gli altri moduli importano da qui."""

from searchjob.cv.fidelity import (
    FidelityError,
    Provenance,
    check_fidelity,
    experience_years,
    provenance,
    unsupported,
)
from searchjob.cv.render import html_to_pdf, pdf_has_text

__all__ = ["FidelityError", "Provenance", "check_fidelity", "experience_years", "html_to_pdf", "pdf_has_text",
           "provenance", "unsupported"]
