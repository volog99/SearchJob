"""Interfaccia pubblica del CV: PDF da HTML e verifica di fedeltà. Gli altri moduli importano da qui."""

from searchjob.cv.fidelity import (
    WHOLE_SHEET,
    AdWords,
    Cited,
    FidelityError,
    Provenance,
    align,
    check_fidelity,
    experience_years,
    facts_beyond,
    provenance,
    sentences,
    unsupported,
    with_ids,
)
from searchjob.cv.render import html_to_pdf, pdf_has_text

__all__ = ["WHOLE_SHEET", "AdWords", "Cited", "FidelityError", "Provenance", "align", "check_fidelity",
           "experience_years", "facts_beyond", "html_to_pdf", "pdf_has_text", "provenance", "sentences", "unsupported",
           "with_ids"]
