"""Contratto (T5): ogni tipo che il backend passa a `notify` ha la sua riga in Impostazioni › Notifiche, così
ogni avviso (in app, sistema, browser) si può spegnere per tipo."""

import ast
import re
from pathlib import Path

from searchjob.notifications.service import OUTSIDE_LABELS

APP = Path(__file__).parents[2] / "searchjob"
SECTION = Path(__file__).parents[3] / "frontend" / "src" / "components" / "Settings" / "NotificationsSection.tsx"
CALLS = {"notify": 2, "_alert": 2}  # posizione del tipo tra gli argomenti
# chiamate con il tipo in una variabile: i valori possibili, letti dal codice
DYNAMIC = {"applications/forms/run.py": {"serve_intervento", "pronta"},
           "applications/stops.py": {"serve_intervento", "pronta"},  # fermate con codice dell'invio (C0)
           "mail/replies.py": {"colloquio", "serve_intervento", "risposta"},
           "ai/runner.py": set()}  # dentro `_alert`: i tipi arrivano dalle sue chiamate


def _constants(tree: ast.Module) -> dict[str, str]:
    return {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
            and isinstance(n.value.value, str) for t in n.targets if isinstance(t, ast.Name)}


def backend_kinds() -> set[str]:
    kinds: set[str] = set()
    for path in APP.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        consts, rel = _constants(tree), path.relative_to(APP).as_posix()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if name not in CALLS or len(node.args) <= CALLS[name]:
                continue
            arg = node.args[CALLS[name]]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                kinds.add(arg.value)
            elif isinstance(arg, ast.Name) and arg.id in consts:
                kinds.add(consts[arg.id])
            else:
                assert rel in DYNAMIC, f"{rel}:{node.lineno}: tipo calcolato, aggiungilo a DYNAMIC"
                kinds |= DYNAMIC[rel]
    return kinds


def test_every_backend_kind_can_be_switched_off() -> None:
    kinds = backend_kinds()
    assert {"colloquio", "scadenza", "candidatura_inviata", "scelta_ai", "chiave"} <= kinds  # il controllo vede
    rows = set(re.findall(r'\["([a-z_]+)", "', SECTION.read_text(encoding="utf-8")))
    assert kinds - rows == set()


def test_every_kind_has_a_generic_title_outside_the_app() -> None:
    assert backend_kinds() - set(OUTSIDE_LABELS) == set()
