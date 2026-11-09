import json
from pathlib import Path

from searchjob.privacy.pseudonymize import PiiMap, pseudonymize, restore
from searchjob.privacy.recognizers import find_pii

DATA = json.loads((Path(__file__).parents[1] / "fixtures/privacy/cases.json").read_text(encoding="utf-8"))


def test_cf_with_valid_checksum_detected_invalid_ignored() -> None:
    assert [s.kind for s in find_pii(f"CF {DATA['valid_cf']}", {})] == ["CF"]
    assert find_pii(f"CF {DATA['invalid_cf']}", {}) == []


def test_known_name_with_apostrophe_and_accent() -> None:
    known = {"nome": "Nicolò", "cognome": "D'Angelo"}
    text = "NICOLO D’ANGELO e nicolò d'angelo"
    out = pseudonymize(text, PiiMap(), known)
    assert "ANGELO" not in out.upper() and "NICOL" not in out.upper()


def test_company_and_city_not_replaced() -> None:
    out = pseudonymize("Marco Bianchi lavora a Logistica Nord S.r.l. a Bergamo", PiiMap(), {"nome": "Marco", "cognome": "Bianchi"})
    assert "Logistica Nord S.r.l." in out and "Bergamo" in out and "Marco" not in out


def test_roundtrip_restore_identity() -> None:
    pii = PiiMap()
    for case in DATA["cases"]:
        masked = pseudonymize(case["text"], pii, case["known"])
        assert restore(masked, pii) == case["text"]


def test_same_value_same_placeholder() -> None:
    pii = PiiMap()
    out = pseudonymize("Marco e ancora Marco", pii, {"nome": "Marco"})
    assert out.count("<NOME_1>") == 2


def test_recall_on_fixtures_at_least_98_percent() -> None:
    total = found = 0
    for case in DATA["cases"]:
        masked = pseudonymize(case["text"], PiiMap(), case["known"])
        for value in case["pii"]:
            total += 1
            found += value not in masked
    assert found / total >= 0.98, f"richiamo {found}/{total}"
