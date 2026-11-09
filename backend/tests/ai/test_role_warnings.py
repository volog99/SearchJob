"""Avvisi non bloccanti sulla scelta del modello di un ruolo (spec Selezione rapida §7.2)."""

from searchjob.ai.catalog import ModelInfo
from searchjob.ai.recommend import RoleRequirements
from searchjob.ai.role_status import role_warnings

CHEAP = ModelInfo(id="economico", provider="x", vision=True, tool_use=True, web_search=True, context=200000,
                  quality={"estrazione": 7}, price_in=1, price_out=4)
PLAIN = ModelInfo(id="semplice", provider="x", context=8000, quality={"estrazione": 5}, price_in=1, price_out=4)


def test_missing_capabilities_are_explained() -> None:
    req = RoleRequirements(category="estrazione", vision=True, tool_use=True, web_search=True, min_context=32000)
    text = " ".join(role_warnings(req, PLAIN, "semplice", CHEAP))
    assert "non legge immagini" in text and "strumenti" in text and "web" in text and "testi lunghi" in text


def test_cost_above_three_times_recommended() -> None:
    req = RoleRequirements(category="estrazione")
    costly = CHEAP.model_copy(update={"id": "caro", "price_in": 10, "price_out": 40})
    assert role_warnings(req, costly, "caro", CHEAP) == ["Costa circa 10 volte il consigliato"]
    same = CHEAP.model_copy(update={"id": "simile", "price_in": 2, "price_out": 8})
    assert role_warnings(req, same, "simile", CHEAP) == []


def test_paid_model_when_recommended_is_free() -> None:
    free = CHEAP.model_copy(update={"id": "gratis", "price_in": 0, "price_out": 0, "local": True})
    assert role_warnings(RoleRequirements(category="estrazione"), CHEAP, "economico", free) == [
        "Costa di più del consigliato, che è gratuito"]


def test_unknown_model_and_empty_values() -> None:
    req = RoleRequirements(category="estrazione")
    assert role_warnings(req, None, "modello-nuovo", CHEAP) == [
        "Caratteristiche non note: non posso controllare se va bene"]
    assert role_warnings(req, None, None, None) == []
    assert role_warnings(req, CHEAP, "economico", None) == []
