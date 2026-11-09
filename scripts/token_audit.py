#!/usr/bin/env python3
"""Analisi dei token di una sessione Claude Code (trascrizione JSONL), senza usare l'AI.

Uso: python3 -I scripts/token_audit.py ~/.claude/projects/<progetto>/<sessione>.jsonl
Mostra, per la sessione intera e per la finestra attuale (dopo l'ultima compattazione):
consumo per strumento e tipo di contenuto, risultati più grandi, uscite Bash per tipo di comando e
ripetizioni nei comandi. Stima: 3,5 caratteri = 1 token.
"""

import collections
import json
import re
import sys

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


if __name__ == "__main__":
    data = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8") if line.strip()]
    marks = [i for i, r in enumerate(data) if "This session is being continued" in json.dumps(r.get("message", {}))[:400]]
    analyse(data, "Intera sessione")
    analyse(data[marks[-1] if marks else 0:], "Finestra attuale (dopo l'ultima compattazione)")
