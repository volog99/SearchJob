"""Token per tappa: `token_audit.py` somma l'uso dichiarato dalla sessione e da ogni subagent (proposta 03/12, voce 4).

Trascrizioni finte: solo la struttura delle righe JSONL di Claude Code, nessun contenuto vero."""

import importlib.util
import json
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "token_audit.py"
spec = importlib.util.spec_from_file_location("token_audit", SCRIPT)
assert spec and spec.loader
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def _assistant(msg_id: str, inp: int, write: int, read: int, out: int, *, tool: bool = False) -> dict:
    """Una risposta del modello; Claude Code ne scrive una riga per blocco, con lo stesso `usage`."""
    block = {"type": "tool_use", "id": f"t-{msg_id}", "name": "Bash", "input": {"command": "ls"}} if tool else {
        "type": "text", "text": "ok"}
    usage = {"input_tokens": inp, "cache_creation_input_tokens": write, "cache_read_input_tokens": read,
             "output_tokens": out}
    return {"type": "assistant", "isSidechain": True, "timestamp": "2026-12-03T10:00:00Z",
            "message": {"id": msg_id, "role": "assistant", "content": [block], "usage": usage}}


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows) + "\n", encoding="utf-8")


def _session(tmp_path: Path) -> Path:
    session = tmp_path / "sessione-finta.jsonl"
    _write(session, [{"type": "user", "message": {"role": "user", "content": "incarico finto"}},
                     _assistant("m1", 10, 100, 1000, 5, tool=True)])
    sub = tmp_path / "sessione-finta" / "subagents"
    a = [_assistant("a1", 2, 20, 200, 7, tool=True), _assistant("a1", 2, 20, 200, 7),  # stessa risposta, 2 righe
         {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t-a1",
                                                                   "content": "x"}]}},
         _assistant("a2", 3, 0, 300, 8)]
    a[0]["timestamp"] = a[1]["timestamp"] = "2026-12-03T11:00:00Z"
    _write(sub / "agent-b.jsonl", a)
    (sub / "agent-b.meta.json").write_text(json.dumps({"agentType": "general-purpose", "description": "Tappa finta"}),
                                           encoding="utf-8")
    later = _assistant("c1", 1, 1, 1, 1)
    later["timestamp"] = "2026-12-03T12:00:00Z"
    _write(sub / "agent-c.jsonl", [later])  # senza meta: il nome è quello del file
    return session


def test_usage_counts_each_response_once(tmp_path: Path) -> None:
    rows = [json.loads(line) for line in (_session(tmp_path).parent / "sessione-finta" / "subagents" /
                                         "agent-b.jsonl").read_text(encoding="utf-8").splitlines() if line]
    u = audit.usage(rows)
    assert (u.responses, u.tools, u.input, u.cache_write, u.cache_read, u.output) == (2, 1, 5, 20, 500, 15)


def test_subagents_named_from_meta_in_time_order(tmp_path: Path) -> None:
    named = audit.subagents(_session(tmp_path))
    assert [n for n, _ in named] == ["Tappa finta (general-purpose)", "agent-c"]
    assert named[1][1].output == 1


def test_no_subagents_folder_gives_empty_list(tmp_path: Path) -> None:
    session = tmp_path / "sola.jsonl"
    _write(session, [_assistant("m1", 1, 1, 1, 1)])
    assert audit.subagents(session) == []


def test_report_prints_one_row_per_subagent_and_total(tmp_path: Path, capsys, monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["token_audit.py", str(_session(tmp_path))])
    audit.main()
    out = capsys.readouterr().out
    section = out[out.index("== Token per subagent"):]
    lines = section.splitlines()
    assert any("sessione principale" in ln and "1000" in ln.replace(".", "") for ln in lines)
    assert any("Tappa finta (general-purpose)" in ln for ln in lines)
    assert any("agent-c" in ln for ln in lines)
    total = next(ln for ln in lines if ln.startswith("totale"))
    # 3 risposte dei subagent + 1 della sessione; uscita 5 + 15 + 1
    assert total.split()[1:3] == ["4", "2"] and total.split()[-1] == "21"
