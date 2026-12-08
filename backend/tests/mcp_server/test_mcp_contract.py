"""Contratto del server MCP: strumenti esposti, conferma degli invii e confini tra i moduli."""

import ast
from pathlib import Path
from typing import Any

import anyio

from searchjob.api.mcp_server.server import KIND, TOOLS, build

SEND = {"invia_candidatura", "invia_sollecito"}
EXPECTED = {"profili", "cerca_annunci", "leggi_annuncio", "candidature", "leggi_candidatura", "aziende", "contatti",
            "appunti", "stato_importazione", "aggiungi_annuncio", "salva_annuncio", "scarta_annuncio",
            "prepara_lettera", "prepara_cv", "prepara_sollecito", *SEND}
PACKAGE = Path(__file__).resolve().parents[2] / "searchjob" / "api" / "mcp_server"
PUBLIC = ("__init__", "models", "service", "api", "schemas")


def _tools() -> list[Any]:
    async def go() -> Any:
        return await build().list_tools()

    return list(anyio.run(go))


def test_tools_exposed_with_italian_description() -> None:
    tools = _tools()
    assert {t.name for t in tools} == EXPECTED == set(KIND)
    assert all(t.description and len(t.description) > 20 for t in tools)
    assert all("s" not in t.input_schema.get("properties", {}) for t in tools)  # la sessione non è un parametro


def test_annotations_follow_the_kind() -> None:
    for tool in _tools():
        hints, kind = tool.annotations, KIND[tool.name]
        assert (kind == "invio") == (tool.name in SEND)
        assert hints.read_only_hint is (kind == "lettura")
        if kind != "lettura":
            assert hints.destructive_hint is (kind == "invio")
            assert hints.open_world_hint is (kind == "invio")


def test_send_tools_ask_confirm_false_by_default() -> None:
    for tool in _tools():
        props, required = tool.input_schema["properties"], tool.input_schema.get("required", [])
        if tool.name in SEND or tool.name in ("appunti", "contatti"):
            assert props["confirm"]["default"] is False and "confirm" not in required
            assert "confirm: true" in (tool.description or "")
        else:
            assert "confirm" not in props
        if tool.name in SEND:  # l'invio vuole anche il codice del riepilogo appena mostrato
            assert props["codice_conferma"]["default"] is None and "codice_conferma" not in required
            assert "codice_conferma" in (tool.description or "")
        else:
            assert "codice_conferma" not in props
        assert not {"accept_risk", "identity_document_ids", "resend"} & set(props)  # mai da un client esterno


def test_every_tool_registered_once() -> None:
    names = [fn.__name__ for fn, _, _ in TOOLS]
    assert len(names) == len(set(names))


def _allowed(module: str) -> bool:
    """Solo interfacce pubbliche: rotte REST, core e i file pubblici dei moduli (come il cricchetto dei confini)."""
    parts = module.split(".")
    if parts[0] != "searchjob":
        return True
    if module.startswith(("searchjob.api.routes.", "searchjob.api.mcp_server.", "searchjob.core.")):
        return True
    if module in ("searchjob.api.deps", "searchjob.api.mcp_server", "searchjob.ai.runner", "searchjob.models"):
        return True
    return len(parts) == 2 or (len(parts) == 3 and parts[2] in PUBLIC)


def test_mcp_server_uses_only_public_interfaces() -> None:
    bad = []
    for path in PACKAGE.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and not _allowed(node.module):
                bad.append(f"{path.name}: {node.module}")
            if isinstance(node, ast.Import):
                bad += [f"{path.name}: {a.name}" for a in node.names if not _allowed(a.name)]
    assert bad == []
