"""Raccordi ISTAT CP2021↔ISCO-08 e ATECO 2025 (T17, spec connettori e carriera §2.8): solo file locali."""

from pathlib import Path

import pytest
import yaml

from searchjob import classifications as cl

CCNL = Path(cl.__file__).parents[1] / "jobs" / "data" / "ccnl.yaml"


def test_occupation_by_cp2021_code() -> None:
    occ = cl.occupation("2.7.1.1.1")
    assert occ is not None
    assert (occ.code, occ.name, occ.isco) == ("2.7.1.1.1", "Analisti e progettisti di software", "251")


@pytest.mark.parametrize("code", ["", "  ", "9.9.9.9.9", "abc"])
def test_unknown_or_empty_codes_are_none(code: str) -> None:
    assert cl.occupation(code) is None
    assert cl.activity(code) is None
    assert cl.ccnl_for_ateco(code) == []
    assert cl.occupations_for_isco(code) == []


def test_occupations_for_isco_use_the_three_digit_group() -> None:
    names = {o.name for o in cl.occupations_for_isco("2512")}  # ISCO a 4 cifre come in ESCO
    assert {"Analisti e progettisti di software", "Analisti di sistema"} <= names
    assert cl.occupations_for_isco("251") == cl.occupations_for_isco("2512")


def test_activity_falls_back_to_the_class() -> None:
    act = cl.activity("47.11.10")
    assert act is not None and act.code == "47.11" and act.level == 4
    assert cl.activity(" 47.11 ") == act
    section = cl.activity("G")
    assert section is not None and section.level == 1


def test_ccnl_for_ateco_is_indicative_and_uses_the_longest_prefix() -> None:
    assert cl.ccnl_for_ateco("25.11.00") == ["C011", "C018"]
    assert cl.ccnl_for_ateco("56.10.11") == ["H05Y"]
    assert cl.ccnl_for_ateco("81.21") == ["K511"]
    assert cl.ccnl_for_ateco("81.30") == []  # cura del paesaggio: nessun CCNL nell'archivio


def test_catalog_is_consistent_with_ccnl_archive_and_ateco_data() -> None:
    known = set(yaml.safe_load(CCNL.read_text(encoding="utf-8"))["contratti"])
    mapping = cl.ccnl_mapping()
    assert mapping
    for prefix, codes in mapping.items():
        assert cl.activity(prefix) is not None and cl.activity(prefix).code == prefix, prefix  # type: ignore[union-attr]
        assert set(codes) <= known, prefix


def test_extracts_are_complete() -> None:
    assert len(cl.all_occupations()) == 813
    assert all(o.isco for o in cl.all_occupations())
