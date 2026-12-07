"""Interfaccia pubblica del CV: PDF da HTML e verifica di fedeltà. Gli altri moduli importano da qui."""

from searchjob.cv.fidelity import (
    AdWords,
    Cited,
    FidelityError,
    Provenance,
    align,
    check_fidelity,
    experience_years,
    provenance,
    sentences,
    unsupported,
    with_ids,
)
from searchjob.cv.render import html_to_pdf, pdf_has_text

__all__ = ["AdWords", "Cited", "FidelityError", "Provenance", "align", "check_fidelity", "experience_years",
           "html_to_pdf", "pdf_has_text", "provenance", "sentences", "unsupported", "with_ids"]
