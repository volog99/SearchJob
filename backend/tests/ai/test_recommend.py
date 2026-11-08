from searchjob.ai.catalog import ModelInfo, load_catalog
from searchjob.ai.recommend import RoleRequirements, recommend


def m(id: str, q: int, price: float, *, vision=False, tools=True, local=False, ctx=200000) -> ModelInfo:  # type: ignore[no-untyped-def]
    return ModelInfo(id=id, provider="x", vision=vision, tool_use=tools, web_search=False, context=ctx,
                     quality={"estrazione": q, "ragionamento": q, "scrittura": q, "codice": q},
                     price_in=price / 5, price_out=price, local=local)


CHEAP, MID, TOP = m("cheap", 5, 1.0), m("mid", 8, 12.0), m("top", 10, 60.0, vision=True)
LOCAL = m("local", 4, 0.0, local=True)


def test_vision_required_filters_out_text_only() -> None:
    rec = recommend(RoleRequirements(category="estrazione", vision=True), [CHEAP, MID, TOP], "bilanciato")
    assert rec.best is not None and rec.best.id == "top"
    assert rec.value is not None and rec.value.id == "top"


def test_level_qualita_prefers_highest_quality() -> None:
    assert recommend(RoleRequirements(category="scrittura"), [CHEAP, MID, TOP], "qualita").best.id == "top"  # type: ignore[union-attr]


def test_level_economico_prefers_cheap() -> None:
    assert recommend(RoleRequirements(category="scrittura"), [CHEAP, MID, TOP], "economico").best.id == "cheap"  # type: ignore[union-attr]


def test_no_available_models_returns_none_with_reason() -> None:
    rec = recommend(RoleRequirements(category="codice", vision=True), [CHEAP], "bilanciato")
    assert rec.best is None and rec.free is None and "Nessun modello" in rec.reason


def test_free_is_local_model() -> None:
    rec = recommend(RoleRequirements(category="scrittura"), [CHEAP, MID, LOCAL], "bilanciato")
    assert rec.free is not None and rec.free.id == "local"


def test_catalog_loads_with_claude_and_ollama() -> None:
    cat = load_catalog()
    assert any(x.provider == "anthropic" for x in cat) and any(x.local for x in cat)
