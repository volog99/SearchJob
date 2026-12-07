"""I0 rifiniture: «Grazie!» in apertura non taglia il corpo che va allo Smistatore (`mail/replies.ai_body`)."""

import pytest

from searchjob.mail.replies import ai_body

SIGNATURE = "Francesca Lombardini\nTalent Acquisition Specialist\nTel. 02 1234 5678"
BODY = "Abbiamo letto il suo CV e vorremmo invitarla a un colloquio lunedì alle 10."


@pytest.mark.parametrize("opener", ["Grazie!", "Grazie mille!", "Grazie.", "Thanks!"])
@pytest.mark.parametrize("sign_off", ["Cordiali saluti,", "Grazie,", "Un saluto"])
def test_thanks_opening_the_message_does_not_cut_the_body(opener: str, sign_off: str) -> None:
    out = ai_body(f"Gentile candidata,\n{opener}\n{BODY}\n{sign_off}\n{SIGNATURE}")
    assert "colloquio lunedì" in out and "Lombardini" not in out and "Talent Acquisition" not in out


@pytest.mark.parametrize("text", [
    # nessun commiato dopo: nel dubbio il taglio resta
    f"Gentile candidata,\n{BODY}\nGrazie!\nUfficio Risorse Umane di Acme Finta S.r.l.\n{SIGNATURE}",
    # dopo «Grazie,» una riga breve della firma e il separatore «--»: «Grazie,» resta il commiato
    f"Gentile candidata,\n{BODY}\nGrazie,\n{SIGNATURE}\n--\nAcme Finta S.p.A.",
    # revisione #266: una riga lunga della firma che finisce con «S.r.l.» non è una frase del messaggio
    f"Gentile candidata,\n{BODY}\nGrazie!\nFrancesca Lombardini, Talent Acquisition presso Acme Finta S.r.l.\n"
    "--\nUfficio Risorse Umane",
    f"Gentile candidata,\n{BODY}\nGrazie!\nFrancesca Lombardini, Talent Acquisition presso Acme Finta S.r.l.\n\n"
    "Il 3 nov 2026 Giulia ha scritto:\n> Allego il CV.\n> Cordiali saluti, Giulia",
    # «Grazie!» dopo il corpo resta il commiato anche con un altro saluto nella firma
    f"Gentile candidata,\n{BODY}\nGrazie!\n{SIGNATURE}\nUn saluto dal team",
])
def test_thanks_sign_off_before_the_signature_still_cuts(text: str) -> None:
    out = ai_body(text)
    assert "colloquio lunedì" in out and "Lombardini" not in out and "Ufficio Risorse Umane" not in out


@pytest.mark.parametrize("tail", ["", "\n--\nAcme Finta S.p.A."])
def test_opening_thanks_without_another_sign_off_still_cuts(tail: str) -> None:
    """Nel dubbio si taglia: «Grazie!» in apertura senza un altro commiato dopo (il solo «--» non conta)."""
    out = ai_body(f"Gentile candidata,\nGrazie!\n{SIGNATURE}{tail}")
    assert "Grazie!" in out and "Lombardini" not in out and "Talent Acquisition" not in out
