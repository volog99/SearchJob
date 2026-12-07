"""Filtro locale per tipo e segnaposti tipizzati (spec dell'invio §6.1): nessun valore del profilo verso l'AI.

Solo dati finti."""

import pytest

from searchjob.applications import redact

PROFILE = {"name": "Mario Bianchi", "email": "mario.bianchi@esempio.it", "phone": "+39 333 123 4567",
           "url": "https://www.linkedin.com/in/mario-bianchi-finto/", "birthDate": "1990-03-15",
           "location": {"address": "Via Garibaldi 12", "postalCode": "23900", "city": "Lecco"}}


def _known(basics: dict | None = None) -> redact.Known:
    return redact.Known.from_sheet({"basics": PROFILE if basics is None else basics}, contacts={})


def test_the_example_of_the_spec() -> None:
    text = "RAL 35.000, disponibile dal 15/03/2027, abito a Lecco"
    assert redact.redact(text, _known()) == "RAL <IMPORTO>, disponibile dal <DATA>, abito a <CITTA>"


@pytest.mark.parametrize(("text", "masked", "kept"), [
    ("Nato il 1990-03-15", "<DATA>", "1990-03-15"),
    ("Data: 15-03-1990 e anche 15.03.1990", "<DATA>", "15.03.1990"),
    ("Disponibile dal 1 marzo 2027", "<DATA>", "marzo 2027"),
    ("Profilo: https://www.linkedin.com/in/mario-bianchi-finto/", "<URL>", "linkedin"),
    ("Sito www.mariobianchi-finto.it", "<URL>", "mariobianchi"),
    ("Chiedo 1.800 € netti", "<IMPORTO>", "1.800"),
    ("RAL desiderata 35k", "<IMPORTO>", "35k"),
    ("RAL 32000 euro", "<IMPORTO>", "32000"),
    ("CAP 23900", "<CAP>", "23900"),
    ("Abito in Via Garibaldi 12", "<INDIRIZZO>", "Garibaldi"),
    ("CF RSSMRA80A01H501X", "<CODICE>", "RSSMRA80A01H501X"),
    ("matricola: AB12345", "matricola: <CODICE>", "AB12345"),
    ("N. matricola 4521", "matricola <CODICE>", "4521"),
    ("Scrivimi a mario.bianchi@esempio.it", "<EMAIL>", "mario.bianchi"),
    ("Abito a lecco", "<CITTA>", "lecco"),
])
def test_values_by_type_are_masked(text: str, masked: str, kept: str) -> None:
    out = redact.redact(text, _known())
    assert masked in out and kept not in out


@pytest.mark.parametrize("text", [
    "Ho 3 anni di esperienza come magazziniere.",
    "Lavoro su turni 6-14 e 14-22.",
    "Disponibile da subito, anche il sabato.",
    "Patente B e muletto dal 2018.",
    "Mi piace la Leccornia del bar.",
    "Ho seguito l'iscrizione dei nuovi clienti e la matricola del reparto.",
    "Sì",
])
def test_innocent_text_is_not_touched(text: str) -> None:
    """Falso positivo: un testo innocuo che somiglia (anni, turni, un anno, una parola con dentro la città)."""
    assert redact.redact(text, _known()) == text


def test_empty_profile_masks_only_by_form() -> None:
    known = _known({})
    assert redact.redact("Abito a Lecco, RAL 30.000", known) == "Abito a Lecco, RAL <IMPORTO>"


@pytest.mark.parametrize(("canonical", "text", "placeholder"), [
    ("telefono", "3331234567", "<TELEFONO:ok>"),
    ("telefono", "+39 333 123 4567", "<TELEFONO:ok>"),
    ("telefono", "333 765 4321", "<TELEFONO:diverso>"),
    ("email", "Mario.Bianchi@esempio.it", "<EMAIL:ok>"),
    ("nome", "Mario", "<NOME:ok>"),
    ("cognome", "bianchi", "<NOME:ok>"),
    ("nome_completo", "Bianchi Mario", "<NOME:ok>"),
    ("nome_completo", "Luigi Verdi", "<NOME:diverso>"),
    ("citta", "LECCO", "<CITTA:ok>"),
    ("citta", "Lecco (LC)", "<CITTA:ok>"),  # opzione di un menu
    ("citta", "Leccornia", "<CITTA:diverso>"),
    ("linkedin", "linkedin.com/in/mario-bianchi-finto", "<URL_PROFILO:ok>"),
    ("linkedin", "https://linkedin.com/in/altro", "<URL_PROFILO:diverso>"),
    ("data_nascita", "15/03/1990", "<DATA_NASCITA:ok>"),
    ("data_nascita", "15.03.1990", "<DATA_NASCITA:ok>"),
    ("data_nascita", "16/03/1990", "<DATA_NASCITA:diverso>"),
    ("indirizzo", "via garibaldi 12", "<INDIRIZZO:ok>"),
    ("cap", "23900", "<CODICE:ok>"),
    ("codice_fiscale", "RSSMRA80A01H501X", "<CODICE:diverso>"),  # nel profilo non c'è: mai «ok» a caso
    ("privacy_consenso", "true", "<CONSENSO:ok>"),
    ("privacy_consenso", "Sì, acconsento", "<CONSENSO:ok>"),
    ("privacy_consenso", "Non acconsento", "<CONSENSO:diverso>"),
    ("campo_sconosciuto", "qualcosa", "<CAMPO:diverso>"),
])
def test_profile_fields_become_typed_placeholders(canonical: str, text: str, placeholder: str) -> None:
    assert redact.placeholder(canonical, text, _known()) == placeholder


def test_empty_profile_never_says_ok() -> None:
    """Profilo vuoto: un valore scritto «dal profilo» non ha riscontro, quindi è diverso (e `final` blocca)."""
    known = _known({})
    for canonical, text in (("telefono", "3331234567"), ("email", "a@b.it"), ("nome", "Mario"), ("citta", "Lecco")):
        assert redact.placeholder(canonical, text, known).endswith(":diverso>")


def test_contacts_override_the_sheet() -> None:
    known = redact.Known.from_sheet({"basics": PROFILE}, contacts={"phone": "348 000 1111",
                                                                   "email": "candidature@esempio.it"})
    assert redact.placeholder("telefono", "3480001111", known) == "<TELEFONO:ok>"
    assert redact.placeholder("email", "candidature@esempio.it", known) == "<EMAIL:ok>"
