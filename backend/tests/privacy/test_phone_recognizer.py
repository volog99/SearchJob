"""Telefoni italiani: cellulari scritti in ogni modo (errore 523) e guardia sui numeri che non sono telefoni."""

import pytest

from searchjob.privacy.pseudonymize import PiiMap, pseudonymize

PHONES = [
    "393331234567",  # prefisso 39 senza «+» né spazi (errore 523)
    "39 333 1234567",
    "39-333-123-4567",
    "3331234567",
    "333 123 4567",
    "333.123.4567",
    "+39 333 1234567",
    "0039 3331234567",
    "02 12345678",
    "39333123451",  # 39 + cellulare di 9 cifre: passa anche il controllo della partita IVA, ma inizia per 3
    "01234567890",  # 11 cifre che iniziano per 0 senza il controllo di una partita IVA: un fisso
]


@pytest.mark.parametrize("phone", PHONES)
def test_italian_phone_numbers_are_masked(phone: str) -> None:
    assert pseudonymize(f"chiamare il {phone} oggi", PiiMap(), {}) == "chiamare il <TEL_1> oggi"


def test_whatsapp_link_number_is_masked() -> None:
    assert pseudonymize("scrivi su wa.me/393331234567", PiiMap(), {}) == "scrivi su wa.me/<TEL_1>"


NOT_PHONES = [
    "id 33312345-0212-4345-8333-123456789012",  # UUID (errore 520)
    "ordine n. 1234567890123",  # numero d'ordine di 13 cifre
    "annuncio 401234567890",  # id di 12 cifre che non inizia per 39 + cellulare
    "rif. 3933312345678",  # 13 cifre: 39 + 11 cifre, nessun cellulare italiano è così lungo
    "pubblicato il 20261203",  # data compatta
    "pubblicato il 03122026",  # data compatta ggmmaaaa: «03» somiglierebbe a un prefisso
    "scade il 03.12.2026",  # data con i punti: «03» somiglierebbe a un prefisso
    "scade il 03-12-2026",
    "CAP 20121 Milano, 00184 Roma",
    "RAL 35.000 €, premio 1.500,00 €",
    "fatturato di 350.000.000 di euro",  # cifre come un cellulare (350 + 6), ma è un importo
    "capitale € 1.350.000.000",  # importo: niente telefono dentro un numero più lungo
    "P.IVA 01234567897",  # partita IVA con il controllo giusto
    "Partita IVA 09876543217 e 12345678903",
    "P.IVA 31234567894",  # inizia per 3 come un cellulare, ma ha 11 cifre e il controllo giusto
    "codice ATECO 62.01.00 e 47.11.10",
    "professione CP2021 2.1.1.4.1 e 3.1.2.5.0",
]


@pytest.mark.parametrize("text", NOT_PHONES)
def test_numbers_that_are_not_phones_stay_intact(text: str) -> None:
    assert pseudonymize(text, PiiMap(), {}) == text


def test_ambiguous_ids_shaped_like_mobiles_are_masked() -> None:
    """Scelta voluta: un id di 10 cifre che inizia per 3xx, o di 12 che inizia per 39 + 3xx, è identico a un
    cellulare e nel testo non si distingue. Si maschera (prima la privacy); nei link degli annunci il numero
    resta intatto perché il percorso del `link` non passa dalla maschera MCP (errore 522).
    Allo stesso modo una partita IVA che inizia per 393 resta mascherata: è identica a 39 + un cellulare di 9
    cifre. Per contro un fisso di 8 cifre attaccate con la forma di una data valida (`05121987`) passa: è raro,
    e le date compatte negli annunci sono molto più frequenti."""
    for text in ("annuncio 3912345678", "ordine 393123456789", "P.IVA 39333123451"):
        assert "<TEL_1>" in pseudonymize(text, PiiMap(), {})


# Date e telefoni insieme (errore 2 di difetti-p5-d1): due date affiancate di una carta non sono un telefono, ma un
# telefono subito prima o dopo una data resta mascherato
DATES_SIDE_BY_SIDE = [
    "01.02.2021 12.03.2032",  # emissione e scadenza della carta d'identità
    "01-02-2021 12-03-2032",
    "01/02/2021 12/03/2032",
    "01.02.2021 05.03.2032",  # anche la seconda data comincia per 0, come un prefisso
    "01.02.2021  12.03.2032",
    "pubblicato il 03122026 12:00",  # data attaccata seguita dall'ora
    "dal 03.12.2026 al 05.01.2027",
]


@pytest.mark.parametrize("text", DATES_SIDE_BY_SIDE)
def test_dates_side_by_side_are_not_phones(text: str) -> None:
    assert pseudonymize(text, PiiMap(), {}) == text


PHONES_NEXT_TO_DATES = [
    ("01.02.2021 02 12345678", "01.02.2021 <TEL_1>"),
    ("01.02.2021 3331234567", "01.02.2021 <TEL_1>"),
    ("01.02.2021 333 123 4567", "01.02.2021 <TEL_1>"),
    ("01-02-2021 333-123-4567", "01-02-2021 <TEL_1>"),
    ("05.03.2032 333.123.4567", "05.03.2032 <TEL_1>"),
    ("01.02.2021 +39 333 1234567", "01.02.2021 <TEL_1>"),
    ("01/02/2021 0039 3331234567", "01/02/2021 <TEL_1>"),
    ("03122026 0371 123456", "03122026 <TEL_1>"),
    ("333 1234567 01.02.2021", "<TEL_1> 01.02.2021"),
    ("02 12345678 12-03-2032", "<TEL_1> 12-03-2032"),
    ("dal 01.02.2021 tel. 333 1234567 fino al 12.03.2032", "dal 01.02.2021 tel. <TEL_1> fino al 12.03.2032"),
]


@pytest.mark.parametrize(("text", "expected"), PHONES_NEXT_TO_DATES)
def test_phone_next_to_a_date_is_still_masked(text: str, expected: str) -> None:
    assert pseudonymize(text, PiiMap(), {}) == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("Data di nascita: 01.02.1990 12.03.2032", "Data di nascita: <NASCITA_1> 12.03.2032"),
    ("nata il 05.01.1990 a Lodi", "nata il <NASCITA_1> a Lodi"),
    ("nato il 05-01-1990 tel. 333 1234567", "nato il <NASCITA_1> tel. <TEL_1>"),
    ("Data di nascita: 12/03/1988", "Data di nascita: <NASCITA_1>"),
])
def test_birth_date_stays_masked_next_to_other_dates_and_phones(text: str, expected: str) -> None:
    assert pseudonymize(text, PiiMap(), {}) == expected


def test_identity_card_dates_reach_the_ai_whole() -> None:
    """La carta d'identità della prova P5: la scadenza arriva intera all'AI, le intestazioni non sono un nome."""
    for text in ("REPUBBLICA ITALIANA\nEMISSIONE / ISSUING SCADENZA / EXPIRY\n01.02.2021 12.03.2032",
                 "EMISSIONE SCADENZA\n01.02.2021 12.03.2032"):
        assert pseudonymize(text, PiiMap(), {}) == text


@pytest.mark.parametrize("surname", ["Rossini", "Carta", "Patente", "Passaporto", "Ministero", "Repubblica",
                                     "Italiana", "Emissione", "Scadenza"])
@pytest.mark.parametrize("known", [{}, {"nome": "Marco", "cognome": "Bianchi"}])
def test_real_name_in_heading_is_still_masked(surname: str, known: dict[str, str]) -> None:
    """Le parole delle intestazioni dei documenti possono essere cognomi («Giulia Carta»): la riga resta un nome."""
    sent = pseudonymize(f"Giulia {surname}\nVia dei Tigli 5", PiiMap(), known)
    assert sent.startswith("<NOME_1>\n") and surname not in sent
