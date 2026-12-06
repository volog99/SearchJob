"""Gli elenchi di provider, portali e preset email vivono solo nel catalogo (spec Selezione rapida §3)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SOURCES = [*sorted((ROOT / "backend" / "searchjob").rglob("*.py")),
           *sorted((ROOT / "frontend" / "src").rglob("*.ts*"))]
SKIP = ("frontend/src/client/", "routeTree.gen.ts")


def _hits(needle: str) -> list[str]:
    out = []
    for path in SOURCES:
        rel = path.relative_to(ROOT).as_posix()
        if any(s in rel for s in SKIP):
            continue
        if needle in path.read_text(encoding="utf-8"):
            out.append(rel)
    return out


def test_no_hardcoded_provider_urls_or_lists() -> None:
    for needle in ("api.openai.com", "openrouter.ai/api", "api.deepseek.com", "localhost:11434", "localhost:1234",
                   "Anthropic (Claude)"):
        assert _hits(needle) == [], needle


def test_no_hardcoded_portal_lists() -> None:
    for needle in ('("linkedin", "infojobs", "indeed")', '["linkedin", "infojobs", "indeed"]',
                   '"infojobs.it": "infojobs"', '("linkedin", "indeed")'):
        assert _hits(needle) == [], needle


def test_no_hardcoded_email_presets() -> None:
    for needle in ("smtp.gmail.com", "smtp.office365.com", "smtp.libero.it"):
        assert _hits(needle) == [], needle
