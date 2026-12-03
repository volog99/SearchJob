"""Gli E2E non toccano mai l'app vera (S3): backend, interfaccia e dati delle prove sono separati."""

from pathlib import Path

REPO = Path(__file__).parents[3]


def test_e2e_never_reuses_the_real_app() -> None:
    script = (REPO / "scripts" / "e2e.sh").read_text(encoding="utf-8")
    code = "\n".join(line.split("#")[0] for line in script.splitlines())
    assert ":8000" not in code and "5173" not in code  # porte dell'app vera
    for var in ("SEARCHJOB_DATA_DIR=", "DATABASE_URL=", "SECRET_KEY=", "FIRST_SUPERUSER=", "VITE_API_URL="):
        assert f"export {var}" in code or f" {var}" in code, var  # ogni valore è di prova, mai dal .env


def test_e2e_backend_never_reaches_the_network() -> None:
    """EURES e le fonti remote sono accese di serie (03/12/2026): il backend delle prove non le legge davvero."""
    script = (REPO / "scripts" / "e2e.sh").read_text(encoding="utf-8")
    code = "\n".join(line.split("#")[0] for line in script.splitlines())
    for var in ("SOURCES_ONLINE=false", "ROUTING_ENABLED=false", "SCHEDULE_SEARCH=false"):
        assert f" {var} " in code, var


def test_playwright_does_not_reuse_a_server_on_the_test_port() -> None:
    config = (REPO / "frontend" / "playwright.config.ts").read_text(encoding="utf-8")
    assert "E2E_WEB_PORT" in config and "!webPort" in config and "--strictPort" in config
