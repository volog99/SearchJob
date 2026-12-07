"""Contratto della fedeltà con la provenienza (spec 2026-12-07 §6.5): un fatto senza origine blocca."""

from searchjob.cv import fidelity
from searchjob.profiles import Sheet


def test_a_fact_without_origin_blocks() -> None:
    found = fidelity.provenance(Sheet(), "Ho guidato il carrello elevatore per 5 anni alla Ditta Finta.")
    assert found and fidelity.unsupported(found)  # profilo vuoto: niente da citare, quindi blocca


def test_empty_text_has_nothing_to_check() -> None:
    assert fidelity.provenance(Sheet(), "") == []
    assert fidelity.provenance(Sheet(), "   ") == []


def test_only_facts_without_ref_block() -> None:
    items = [fidelity.Provenance(sentence="Grazie per l'attenzione.", ref=None, kind="libera"),
             fidelity.Provenance(sentence="Magazziniere alla Ditta Finta.", ref="work[0]", kind="fatto"),
             fidelity.Provenance(sentence="Patente C.", ref=None, kind="fatto")]
    assert fidelity.unsupported(items) == [items[2]]
