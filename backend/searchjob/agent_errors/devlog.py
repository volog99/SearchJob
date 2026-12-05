"""Errori di sviluppo da `docs/ottimizzazione/errori.md` (spec Errori agenti §4): sola lettura, riletto quando
cambia la data di modifica. Righe malformate saltate con un avviso; senza livello vale «Medio»."""

from dataclasses import dataclass, field
from pathlib import Path

from searchjob.agent_errors.models import SEVERITIES

DEV_LOG = Path(__file__).resolve().parents[3] / "docs" / "ottimizzazione" / "errori.md"


@dataclass(frozen=True)
class DevError:
    number: int
    severity: str
    phase: str
    error: str
    rule: str


@dataclass
class DevLog:
    errors: list[DevError] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    missing: bool = False


_cache: dict[Path, tuple[tuple[int, int], DevLog]] = {}


def _cells(line: str) -> list[str]:
    """Celle di una riga di tabella; «\\|» (come su GitHub) e «|» dentro `codice` non separano."""
    cells, current, in_code, escaped = [], [], False, False
    row = line.strip().removeprefix("|")
    for ch in row[:-1] if row.endswith("|") and not row.endswith("\\|") else row:
        if escaped and ch == "|":
            current[-1] = ch  # «\|» diventa «|»
            escaped = False
            continue
        escaped = ch == "\\"
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(ch)
    cells.append("".join(current).strip())
    return cells


def _parse(text: str) -> DevLog:
    log, header = DevLog(), None
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            header = None if not line.strip() else header
            continue
        cells = _cells(line)
        if cells and cells[0] == "#":
            header = [c.lower() for c in cells]
            continue
        if header is None or set("".join(cells)) <= set("-: "):
            continue
        col = {name: i for i, name in enumerate(header)}
        if len(cells) != len(header) or not cells[0].isdigit():
            log.warnings.append(f"Riga saltata perché malformata: {line.strip()[:80]}")
            continue
        level = cells[col["gravità"]].lower() if "gravità" in col else ""
        log.errors.append(DevError(number=int(cells[0]), severity=level if level in SEVERITIES else "medio",
                                   phase=cells[col.get("fase/task", 2)], error=cells[col.get("errore", 1)],
                                   rule=cells[col.get("regola applicata", 3)]))
    return log


def read(path: Path | None = None) -> DevLog:
    path = path or DEV_LOG
    try:
        stat = path.stat()
    except OSError:
        return DevLog(missing=True)
    key = (stat.st_mtime_ns, stat.st_size)  # non il solo mtime: su Windows due scritture ravvicinate lo condividono
    if (cached := _cache.get(path)) and cached[0] == key:
        return cached[1]
    log = _parse(path.read_text(encoding="utf-8"))
    _cache[path] = (key, log)
    return log
