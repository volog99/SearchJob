"""Campi etichettati dei documenti d'identità tolti prima del cloud (difetto 1 della prova P5): cognome, nome,
nascita, residenza, numero del documento e codice fiscale anche se non sono nel profilo. Solo dati finti."""

import pytest

from searchjob.privacy import PiiMap, pseudonymize, strip_identity

MRZ = "C<ITACA00000AA0<<<<<<<<<<<<<<<\n8803124F3203126ITA<<<<<<<<<<<0\nROSSINI<<GIULIA<<<<<<<<<<<<<<<<"
# Carta d'identità elettronica: etichette bilingui, valore sulla riga dopo
CIE = """REPUBBLICA ITALIANA
MINISTERO DELL'INTERNO
CARTA DI IDENTITA / IDENTITY CARD
COMUNE DI / MUNICIPALITY
LODI
COGNOME / SURNAME
ROSSINI
NOME / NAME
GIULIA

LUOGO E DATA DI NASCITA / PLACE AND DATE OF BIRTH
CREMA (CR) 12.03.1988
SESSO / SEX STATURA / HEIGHT CITTADINANZA / NATIONALITY
F 165 ITA
EMISSIONE / ISSUING SCADENZA / EXPIRY
01.02.2021 12.03.2032
CA00000AA
CODICE FISCALE / FISCAL CODE
RSSGLI88C52D142Z
INDIRIZZO DI RESIDENZA / RESIDENCE
VIA DEI TIGLI 5 LODI (LO)
""" + MRZ
# Etichette con i due punti, valore sulla stessa riga
COLON = """CARTA D'IDENTITA
Cognome: ROSSINI
Nome: GIULIA
Luogo di nascita: CREMA (CR)
Data di nascita: 12/03/1988
Residenza: Ospedaletto Lodigiano
Indirizzo: Via dei Tigli 5
N. documento: CA00000AA
Codice fiscale: RSSGLI88C52D142Z
Data di scadenza: 12/03/2032"""
# Senza due punti, più campi sulla stessa riga (vecchia carta)
INLINE = """CARTA D'IDENTITA N. AB 0000000
Cognome ROSSINI Nome GIULIA
nato il 12/03/1988 a CREMA
Residenza OSPEDALETTO LODIGIANO
Data di scadenza 12/03/2032"""
# Passaporto: numero del campo tra parentesi, etichette in colonna e valori dopo
PASSPORT = """PASSAPORTO / PASSPORT
Cognome (1) Surname
Nome (2) Given names
ROSSINI
GIULIA
Luogo di nascita (4) Place of birth
CREMA
Data di scadenza (8) Date of expiry
12 MAR 2032"""
# Patente: campi numerati (1 cognome, 2 nome, 3 nascita, 5 numero, 8 residenza)
LICENCE = """PATENTE DI GUIDA
REPUBBLICA ITALIANA
1. ROSSINI
2. GIULIA
3. 12/03/88 CREMA (CR)
4a. 01/02/2021 4b. 12/03/2032
4c. MIT-UCO
5. U1AB00000Z
8. OSPEDALETTO LODIGIANO
9. B"""
# Passaporto italiano: etichette in tre lingue, numero del campo in fondo, rumore dell'OCR davanti
PASSPORT_3 = """PASSAPORTO / PASSPORT / PASSEPORT
|| Cognome/Surname/Nom (1)
| —
ROSSINI
— Nome/Given Names/Prénoms (2)
GIULIA
Data di nascita/Date of birth/Date de naissance (4)
12 MAR 1988
_ Luogo di nascita/Place of birth/Lieu de naissance (6)
CREMA
Data di scadenza/Date of expiry/Date d'expiration (9)
12 MAR 2032"""
# Carta cartacea: il luogo di nascita è la riga «a …» sotto «nato il», anche dopo gli estremi dell'atto
PAPER = """CARTA D'IDENTITA
‘COGNOME ROSSINI
_ NOME GIULIA
nata il 12/03/1988
(atto n. 123 P. I S. A)
a CREMA ( CR )
Scadenza 12/03/2032"""
# Numero del campo letto male dall'OCR («(l)», «(I)», «(1» senza chiusa) e «A …» in maiuscolo nella carta cartacea
MISREAD = """PASSAPORTO / PASSPORT / PASSEPORT
Cognome/Surname/Nom (l)
ROSSINI
Nome/Given Names/Prénoms (I)
GIULIA
Luogo di nascita/Place of birth/Lieu de naissance (6
CREMA
CARTA D'IDENTITA
NATA IL 12/03/1988
A CREMA ( CR )
SCADENZA 12/03/2032"""
SECRETS = ("ROSSINI", "GIULIA", "CREMA", "1988", "/88", "TIGLI", "OSPEDALETTO", "CA00000AA", "AB 0000000",
           "RSSGLI88C52D142Z", "U1AB00000Z")
PROFILES = [{}, {"nome": "Marco", "cognome": "Bianchi"}]  # profilo vuoto e profilo di un'altra persona


@pytest.mark.parametrize("known", PROFILES)
@pytest.mark.parametrize("text", [CIE, COLON, INLINE, PASSPORT, LICENCE, PASSPORT_3, PAPER, MISREAD],
                         ids=["cie", "due_punti", "in_riga", "passaporto", "patente", "passaporto_3_lingue", "cartacea",
                              "letto_male"])
def test_identity_fields_never_reach_the_cloud(text: str, known: dict[str, str]) -> None:
    sent = pseudonymize(strip_identity(text), PiiMap(), known)  # come nel runner verso il cloud
    assert not [s for s in SECRETS if s in sent], sent
    assert "2032" in sent  # la scadenza resta: serve all'Analista


def test_labels_and_document_kind_stay() -> None:
    sent = strip_identity(CIE)
    for kept in ("CARTA DI IDENTITA", "COGNOME / SURNAME", "SCADENZA / EXPIRY", "F 165 ITA", "COMUNE DI"):
        assert kept in sent
    assert "<<" not in sent  # le righe MRZ restano tolte


def test_empty_text_and_text_without_fields() -> None:
    assert strip_identity("") == ""
    assert strip_identity("CARTA D'IDENTITA\nScadenza 12/03/2032") == "CARTA D'IDENTITA\nScadenza 12/03/2032"


def test_identity_masking_does_not_touch_phrases_inside_a_line() -> None:
    """Falso positivo: «nome» dentro una frase non è un'etichetta, nemmeno in un documento d'identità."""
    text = "Rilasciata dal Comune, indicare il nome dell'azienda e il cognome del titolare"
    assert strip_identity(text) == text


def test_numbered_lines_are_fields_only_on_a_driving_licence() -> None:
    """Falso positivo: «1.» è il cognome solo nella patente, non in un elenco di un altro documento."""
    text = "CARTA D'IDENTITA\n1. Valida per l'espatrio\n2. Rinnovo entro la scadenza"
    assert strip_identity(text) == text


# --- tutti i testi verso il cloud (attestati, CV): «Cognome:» e «Nome:» etichettati ---

@pytest.mark.parametrize("known", PROFILES)
def test_labelled_single_values_are_pseudonymized_in_any_text(known: dict[str, str]) -> None:
    text = "ATTESTATO DI FREQUENZA\nCognome: ROSSINI\nNome: Giulia\nLuogo di nascita: Crema (CR)\nOre: 8"
    sent = pseudonymize(text, PiiMap(), known)
    assert "ROSSINI" not in sent and "Giulia" not in sent and "Crema" not in sent
    assert "Cognome:" in sent and "Ore: 8" in sent


@pytest.mark.parametrize("text", ["Cognome: ROSSINI Nome: GIULIA", "Nome: Giulia Luogo di nascita: Crema"])
def test_two_labelled_values_on_one_line(text: str) -> None:
    """Il valore non inghiotte l'etichetta che segue: anche il secondo valore è pseudonimizzato."""
    sent = pseudonymize(text, PiiMap(), {})
    assert not [s for s in ("ROSSINI", "GIULIA", "Giulia", "Crema") if s in sent], sent
    assert "Nome:" in sent or "Luogo di nascita:" in sent


@pytest.mark.parametrize("text", [
    "Indicare il nome dell'azienda e il nome del referente.",
    "Nome azienda: Logistica Nord Srl",
    "Nome: Logistica Nord Srl",
    "Il cognome e il nome vanno scritti in stampatello.",
    "Dal 2020 il nome Logistica Nord indica tutto il gruppo.",
    "Nome:\nCognome:",
])
def test_labelled_recognizer_false_positives(text: str) -> None:
    assert pseudonymize(text, PiiMap(), {}) == text
