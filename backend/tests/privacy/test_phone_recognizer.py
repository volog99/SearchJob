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
