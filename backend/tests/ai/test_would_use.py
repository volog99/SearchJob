"""«Cosa userebbe SearchJob» con una chiave in verifica (spec Verifica chiavi §4): nessun salvataggio."""

from searchjob.ai.keycheck import offers_for, would_use
from searchjob.ai.roles import ordered_roles
from searchjob.ai.runner import ROLES_DIR


def test_would_use_one_row_per_role_with_only_the_given_models() -> None:
    rows = would_use(["claude-haiku-5-5", "claude-sonnet-5-5"], "bilanciato")
    labels = [spec.label for spec in ordered_roles(ROLES_DIR)]
    assert [r["role"] for r in rows] == labels
    assert {r["model"] for r in rows} <= {"claude-haiku-5-5", "claude-sonnet-5-5", None}
    assert any(r["model"] for r in rows)


def test_would_use_unknown_models_gives_no_choice() -> None:
    assert all(r["model"] is None for r in would_use(["modello-sconosciuto"], "qualita"))


def test_offers_mark_unknown_and_star_best() -> None:
    offers = {o["id"]: o for o in offers_for(["claude-opus-5-5", "claude-haiku-5-5", "sconosciuto"])}
    assert offers["sconosciuto"]["in_catalog"] is False and offers["sconosciuto"]["caps"] == []
    assert "scrittura" in offers["claude-opus-5-5"]["star"] and not offers["claude-haiku-5-5"]["star"]
