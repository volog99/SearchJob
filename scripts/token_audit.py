#!/usr/bin/env python3
"""Analisi dei token di una sessione Claude Code (trascrizione JSONL), senza usare l'AI.

Uso: python3 -I scripts/token_audit.py ~/.claude/projects/<progetto>/<sessione>.jsonl
Mostra, per la sessione intera e per la finestra attuale (dopo l'ultima compattazione):
consumo per strumento e tipo di contenuto, risultati più grandi, uscite Bash per tipo di comando e
ripetizioni nei comandi. Stima: 3,5 caratteri = 1 token.
In fondo i token veri (campo `usage`) della sessione e di ogni subagent della cartella `<sessione>/subagents/`,
una riga ciascuno, e il totale: è il consumo per tappa quando ogni tappa va a un subagent.
"""

import collections
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

TOK = 3.5
REPEATS = {
    "blocchi python old= (testo duplicato)": r"old='''[\s\S]*?'''",
    "heredoc cat > file (codice nuovo)": r"cat > \S+ <<'?EOF'?[\s\S]*?\nEOF",
    "trailer di commit": r"Co-Authored-By: Claude[^\n]*\nClaude-Session: \S+",
    "percorsi lunghi delle skill": r"/root/\.claude/plugins/\S+",
}


def _size(x: object) -> int:
    return len(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False))


def _items(rows: list[dict]) -> list[tuple[str, dict]]:
    out = []
    for r in rows:
        m = r.get("message") or {}
        content = m.get("content")
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        out += [(m.get("role") or r.get("type") or "", c) for c in content or [] if isinstance(c, dict)]
    return out


def _kind(cmd: str) -> str:
    if re.search(r"pytest|quick\.sh|check\.sh|mutate\.sh", cmd):
        return "test/lint"
    if re.search(r"(sed -n|grep -n|cat third_party|outline\.sh|head |ls )", cmd[:200]):
        return "lettura codice"
    if "alembic" in cmd or "mig.sh" in cmd:
        return "migrazioni"
    if "git " in cmd[:200] or "commit.sh" in cmd:
        return "git"
    return "altro"


def analyse(rows: list[dict], label: str) -> None:
    by, calls, tool_of, big = collections.Counter(), collections.Counter(), {}, []
    bash_cmd, bash_out, bash_n, cmds = {}, collections.Counter(), collections.Counter(), []
    for role, c in _items(rows):
        t = c.get("type")
        if t == "text":
            txt = c.get("text", "")
            noise = "system-reminder" in txt or "SYSTEM NOTIFICATION" in txt
            by["promemoria di sistema" if noise else f"testo {role}"] += len(txt)
        elif t == "thinking":
            by["ragionamento"] += _size(c.get("thinking", ""))
        elif t == "tool_use":
            tool_of[c["id"]] = c["name"]
            calls[c["name"]] += 1
            by["input " + c["name"]] += _size(c.get("input"))
            if c["name"] == "Bash":
                bash_cmd[c["id"]] = c["input"].get("command", "")
                cmds.append(bash_cmd[c["id"]])
        elif t == "tool_result":
            name, n = tool_of.get(c.get("tool_use_id"), "?"), _size(c.get("content"))
            by["output " + name] += n
            preview = c.get("content") if isinstance(c.get("content"), str) else json.dumps(c.get("content"))
            big.append((n, name, (preview or "")[:80].replace("\n", " ")))
            if c.get("tool_use_id") in bash_cmd:
                k = _kind(bash_cmd[c["tool_use_id"]])
                bash_out[k] += n
                bash_n[k] += 1
    total = sum(by.values()) or 1
    print(f"\n== {label}: ~{total / TOK / 1e3:.0f}k token, {sum(calls.values())} chiamate")
    for k, v in by.most_common(12):
        print(f"{v / total * 100:5.1f}%  {v / TOK / 1e3:6.1f}k  {k}")
    print("-- risultati più grandi:")
    for n, name, p in sorted(big, reverse=True)[:6]:
        print(f"  {n / TOK / 1e3:5.1f}k  {name}: {p}")
    print("-- uscite Bash per tipo di comando:")
    for k, v in bash_out.most_common():
        print(f"  {v / TOK / 1e3:5.1f}k  {bash_n[k]:3d}×  media {v / bash_n[k] / TOK:5.0f} token  {k}")
    print("-- ripetizioni nei comandi Bash:")
    all_cmds = "\n".join(cmds)
    for name, rx in REPEATS.items():
        found = re.findall(rx, all_cmds)
        print(f"  {sum(map(len, found)) / TOK / 1e3:5.1f}k  {len(found):3d}×  {name}")


@dataclass
class Usage:
    """Token dichiarati dall'API: ogni risposta conta una volta (Claude Code ne scrive una riga per blocco)."""

    responses: int = 0
    tools: int = 0
    input: int = 0
    cache_write: int = 0
    cache_read: int = 0
    output: int = 0

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(*(getattr(self, f) + getattr(other, f) for f in self.__dataclass_fields__))


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]


def usage(rows: list[dict]) -> Usage:
    seen: dict[str, dict] = {}
    tools = 0
    for r in rows:
        m = r.get("message") or {}
        if r.get("type") != "assistant" or not isinstance(m.get("usage"), dict):
            continue
        seen[m.get("id") or f"riga-{len(seen)}"] = m["usage"]
        tools += sum(1 for c in m.get("content") or [] if isinstance(c, dict) and c.get("type") == "tool_use")
    u = Usage(responses=len(seen), tools=tools)
    for x in seen.values():
        u.input += x.get("input_tokens") or 0
        u.cache_write += x.get("cache_creation_input_tokens") or 0
        u.cache_read += x.get("cache_read_input_tokens") or 0
        u.output += x.get("output_tokens") or 0
    return u


def _name(transcript: Path) -> str:
    meta = transcript.with_name(transcript.stem + ".meta.json")
    try:
        m = json.loads(meta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return transcript.stem
    desc, kind = m.get("description") or "", m.get("agentType") or ""
    return f"{desc} ({kind})" if desc and kind else desc or kind or transcript.stem


def subagents(session: Path) -> list[tuple[str, Usage]]:
    """Una voce per subagent, in ordine di avvio; lista vuota se la cartella `subagents/` non c'è."""
    folder = session.with_suffix("") / "subagents"
    found = []
    for f in sorted(folder.glob("*.jsonl")) if folder.is_dir() else []:
        rows = _read(f)
        start = next((r["timestamp"] for r in rows if r.get("timestamp")), "")
        found.append((start, _name(f), usage(rows)))
    return [(name, u) for _, name, u in sorted(found, key=lambda x: x[0])]


def report_usage(session: Path, rows: list[dict]) -> None:
    def num(n: int) -> str:
        return f"{n:,}".replace(",", ".")

    entries = [("sessione principale", usage(rows)), *subagents(session)]
    print(f"\n== Token per subagent (usage dell'API; {len(entries) - 1} subagent)")
    head = ("risposte", "strumenti", "ingresso", "cache scritta", "cache letta", "uscita")
    print(f"{'':42}" + "".join(f"{h:>14}" for h in head))
    total = Usage()
    for name, u in entries:
        total += u
        cells = (u.responses, u.tools, u.input, u.cache_write, u.cache_read, u.output)
        print(f"{name[:40]:42}" + "".join(f"{num(c):>14}" for c in cells))
    cells = (total.responses, total.tools, total.input, total.cache_write, total.cache_read, total.output)
    print(f"{'totale':42}" + "".join(f"{num(c):>14}" for c in cells))


def main() -> None:
    session = Path(sys.argv[1])
    data = _read(session)
    marks = [i for i, r in enumerate(data) if "This session is being continued" in json.dumps(r.get("message", {}))[:400]]
    analyse(data, "Intera sessione")
    analyse(data[marks[-1] if marks else 0:], "Finestra attuale (dopo l'ultima compattazione)")
    report_usage(session, data)


if __name__ == "__main__":
    main()
