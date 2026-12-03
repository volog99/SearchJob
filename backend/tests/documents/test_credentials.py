"""Credenziali digitali europee (EDC) fra i Documenti: se ne legge titolo, ente e data (dati finti)."""

import json
from pathlib import Path

import pytest

from searchjob.documents.readers import read

EDC = Path(__file__).parents[1] / "fixtures" / "europass" / "edc.json"


def test_edc_becomes_readable_text() -> None:
    text = read(EDC.read_bytes(), "corso.json").text
    assert "Credenziale digitale europea" in text
    assert "Intestata a: Mario Rossi" in text
    assert "Rilasciata da: Ente di Formazione Finto" in text
    assert "Titolo: Corso per carrellisti" in text  # l'italiano prima dell'inglese
    assert "Data di rilascio: 2024-06-30" in text


def test_edc_with_prefixed_keys_and_only_english() -> None:
    edc = {"@context": ["http://data.europa.eu/snb/model/context/edc-ap"], "type": "VerifiableCredential",
           "elm:issuer": {"elm:legalName": {"en": "Fake University"}},
           "elm:credentialSubject": {"elm:hasClaim": {"dc:title": {"en": "Bachelor in Testing"}}}}
    text = read(json.dumps(edc).encode(), "titolo.jsonld").text
    assert "Rilasciata da: Fake University" in text and "Titolo: Bachelor in Testing" in text


def test_edc_with_empty_fields_does_not_break() -> None:
    edc = {"type": ["EuropeanDigitalCredential"], "issuer": {}, "credentialSubject": {"hasClaim": []}}
    assert read(json.dumps(edc).encode(), "vuota.json").text == "Credenziale digitale europea (Europass EDC)"


@pytest.mark.parametrize("data", [b'{"SkillsPassport": {}}', b"[1, 2]", b"non json", b"\xff\xfe\x00"])
def test_other_json_is_not_a_document(data: bytes) -> None:
    with pytest.raises(ValueError, match="Formato non supportato"):
        read(data, "altro.json")
