#!/usr/bin/env python3
"""Controlli di una PR per la CI (`.github/workflows/check.yml`) e per `scripts/unisci-tappa.sh`. Solo libreria standard.

  tipo <base> <head>        «documenti» se la PR tocca solo documenti, altrimenti «codice»; anche se git fallisce o il
                            diff è vuoto (si esegue tutto). Esce sempre con 0.
  esito <documenti|codice>  legge da stdin `gh pr view <n> --json statusCheckRollup` e stampa una riga:
                            «unisci <come>», «rilancia <run> <controllo>» o «no <motivo>».
  runs                      legge da stdin lo stesso JSON e stampa i run dei controlli, uno per riga.
  giri <main> <head>        «1» se `head` è l'aggiornamento pulito di `main` di una head che ha già passato gli E2E
                            «3 giri» (unione senza conflitti e senza modifiche a mano), altrimenti «3». Chiede a
                            `gh api` gli esiti dei commit. Esce sempre con 0.
  nomi                      legge da stdin `gh run view <run> --log-failed`: i test falliti (pytest e Playwright).
  annota <file> <data> <controllo>  legge i nomi da stdin, aggiorna la tabella dei test instabili nel file e stampa
                            i test che c'erano già (seconda volta: da mettere nella stabilità).
Uso: python3 -I scripts/controlli_pr.py <comando> ...   (Windows: py -3 -I)
"""
import json
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

# Documenti: docs/**, .claude/** e i .md fuori dalle cartelle dell'app (roles/ sono prompt, backend/ e frontend/
# hanno modelli .md letti a runtime). Tutto il resto, .github/ compreso, è codice.
_DOC_DIRS = ("docs/", ".claude/")
_APP_DIRS = ("roles/", "backend/", "frontend/", "catalog/", "data-static/", "scripts/")
HEAVY = ("Backend, ", "E2E ")  # job pesanti, saltati nelle PR di soli documenti
EXPECTED = 14  # minimo di controlli pesanti: 2 di codice, 6 di test del backend e 6 di E2E «3 giri» (2 SO x 3 parti)
FULL = "3 giri"  # gli E2E dicono nel nome quanti giri fanno: in bozza «1 giro», e una bozza non si unisce
SHORT = "1 giro"
FAST = "1 giro, aggiornamento pulito"  # E2E di un aggiornamento pulito di main: vale come gate (lo calcola `giri`)
WIN_OS = "windows-latest"
ALWAYS = ("Tipo di modifica", "Documenti")


def only_documents(paths: list[str]) -> bool:
    return bool(paths) and all(p.startswith(_DOC_DIRS) or (p.endswith(".md") and not p.startswith(_APP_DIRS))
                               for p in paths)


def kind(base: str, head: str, cwd: Path | None = None) -> str:
    """`git diff` senza rinomine (un file spostato conta col vecchio e col nuovo nome) e con -z (nomi non ASCII
    senza virgolette)."""
    try:
        out = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", f"{base}...{head}"], cwd=cwd,
                             capture_output=True, check=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return "codice"
    paths = [p for p in out.decode("utf-8", "replace").split("\0") if p]
    return "documenti" if only_documents(paths) else "codice"


def _norm(c: dict) -> tuple[str, str, str]:
    """(nome, ok|skip|ko|att, run): solo SUCCESS è verde, SKIPPED è saltato, ogni altra conclusione è rosso."""
    name = c.get("name") or c.get("context") or "?"
    if c.get("__typename") == "StatusContext":
        state = {"SUCCESS": "ok", "PENDING": "att", "EXPECTED": "att"}.get(c.get("state") or "", "ko")
    elif c.get("status") != "COMPLETED":
        state = "att"
    else:
        state = {"SUCCESS": "ok", "SKIPPED": "skip"}.get(c.get("conclusion") or "", "ko")
    m = re.search(r"/actions/runs/(\d+)", c.get("detailsUrl") or "")
    return name, state, m.group(1) if m else ""


def _base(name: str) -> str:
    return name.replace(FAST, "#").replace(FULL, "#").replace(SHORT, "#")


def _is_full(name: str) -> bool:
    """«3 giri» o aggiornamento pulito su ogni sistema; su Windows basta «1 giro» (decisione del capo, 07/12/2026: i
    giri servono a stanare l'instabilità, che non dipende dal sistema: Linux ne fa 3). Una bozza non ha mai Windows."""
    return FULL in name or FAST in name or (WIN_OS in name and SHORT in name)


def _dedupe(checks: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """Più run sulla stessa head (es. bozza poi pronta) danno lo stesso nome due volte: conta lo stato peggiore.
    Un doppione dello stesso run (o senza run) resta, e il conteggio lo rifiuta."""
    rank = {"ko": 3, "att": 2, "ok": 0, "skip": -1}  # il «saltato» di una bozza (Windows) non batte un verde
    worst: dict[str, tuple[str, str, str]] = {}
    out: list[tuple[str, str, str]] = []
    for c in checks:
        prev = worst.get(c[0])
        if prev is None or not c[2] or not prev[2] or c[2] == prev[2]:
            out.append(c)
            worst.setdefault(c[0], c)
        elif rank[c[1]] > rank[prev[1]]:
            out[out.index(prev)] = c
            worst[c[0]] = c
    return out


def _drop_short(checks: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """Toglie gli E2E «1 giro» (corsa in bozza, stessa head) se la stessa parte e lo stesso SO hanno il «3 giri»
    verde: valgono solo i «3 giri»."""
    def strong(n: str) -> bool:  # su Windows anche «1 giro» è un gate, ma cede ai «3 giri»
        return FULL in n or FAST in n

    full_ok = {_base(c[0]) for c in checks if c[0].startswith("E2E ") and strong(c[0]) and c[1] == "ok"}
    return [c for c in checks if not (c[0].startswith("E2E ") and not strong(c[0]) and _base(c[0]) in full_ok)]


def _mergeable(checks: list[tuple[str, str, str]], docs: bool, draft: bool = False) -> tuple[bool, str]:
    if draft:
        return False, "PR in bozza: si unisce solo quando è pronta"
    if not docs:  # un job a matrice saltato (Windows di una bozza) ha il nome non espanso: non è un controllo
        checks = [c for c in checks if not (c[1] == "skip" and "${{" in c[0])]
    heavy = [c for c in checks if c[0].startswith(HEAVY)]
    other = [c for c in checks if not c[0].startswith(HEAVY)]
    green = {c[0] for c in heavy if c[1] == "ok"}
    e2e = [c for c in heavy if c[0].startswith("E2E ")]
    missing = sorted({_base(c[0]) for c in e2e} - {_base(c[0]) for c in e2e if _is_full(c[0]) and c[1] == "ok"})
    if all(c[1] == "ok" for c in checks) and len(heavy) == len(green) >= EXPECTED and not missing:
        return True, f"{len(green)}/{len(heavy)}"
    skipped = any(c[1] == "skip" for c in heavy)
    if not docs:
        if skipped:
            return False, "PR di codice con controlli saltati"
        if missing:
            return False, "manca il «3 giri» verde di: " + ", ".join(m.replace("#", FULL) for m in missing)
        return False, f"controlli verdi {len(green)} su {max(len(heavy), EXPECTED)}"
    names = {c[0] for c in other if c[1] == "ok"}
    groups = all(any(c[0].startswith(h) for c in heavy) for h in HEAVY)
    if (groups and all(c[1] in ("ok", "skip") for c in heavy) and all(c[1] == "ok" for c in other)
            and set(ALWAYS) <= names):
        return True, "solo documenti"
    return False, "PR di soli documenti senza tutti i controlli verdi o saltati"


def verdict(rollup: list[dict], docs: bool, draft: bool = False) -> str:
    checks = _drop_short(_dedupe([_norm(c) for c in rollup]))
    if not checks:
        return "no nessun controllo: la CI non è partita"
    pending = [c[0] for c in checks if c[1] == "att"]
    if pending:
        return f"no controlli in corso o non partiti: {len(pending)}"
    red = [c for c in checks if c[1] == "ko"]
    if len(red) == 1 and red[0][2]:
        name, _, run = red[0]
        healed = [(n, "ok" if n == name else s, r) for n, s, r in checks]
        if _mergeable(healed, docs, draft)[0]:
            return f"rilancia {run} {name}"
    if red:
        return "no controlli rossi: " + ", ".join(c[0] for c in red)
    ok, why = _mergeable(checks, docs, draft)
    return f"{'unisci' if ok else 'no'} {why}"


def runs(rollup: list[dict]) -> list[str]:
    """I run di GitHub Actions dei controlli, senza doppioni (per cercare i tentativi precedenti)."""
    found: list[str] = []
    for c in rollup:
        run = _norm(c)[2]
        if run and run not in found:
            found.append(run)
    return found


_PYTEST = re.compile(r"\b(?:FAILED|ERROR) (\S+::\S+)")
_PLAYWRIGHT = re.compile(r"\d+\) \[[^\]]+\] › (\S+?):\d+:\d+ › (.+?)\s*(?:─|$)")


def failed_names(log: str) -> list[str]:
    names: list[str] = []
    for line in log.splitlines():
        if m := _PYTEST.search(line):
            name = m.group(1)
        elif m := _PLAYWRIGHT.search(line):
            name = f"{m.group(1).replace(chr(92), '/')} › {m.group(2)}"
        else:
            continue
        if name not in names:
            names.append(name)
    return names


HEADER = """# Test instabili

Annotati da `scripts/unisci-tappa.sh` quando un solo controllo è rosso e il suo rilancio (uno solo) è verde.
Un test che compare la seconda volta va nel piano di stabilità. La causa si scrive a mano quando è nota.

| Test | Date | Controlli | Causa |
|---|---|---|---|
"""
_SPLIT = re.compile(r"(?<!\\)\|")


def _cells(line: str) -> list[str]:
    return [c.strip() for c in _SPLIT.split(line.strip().removeprefix("|").removesuffix("|"))]


def _join(values: list[str], new: str) -> str:
    items = [v.strip() for v in values if v.strip()]
    return ", ".join(items if new in items else [*items, new])


def annotate(text: str, names: list[str], date: str, check: str) -> tuple[str, list[str]]:
    """Una riga per test: le date e i controlli si accodano. Testo vuoto: si parte dall'intestazione."""
    lines = (text if text.strip() else HEADER).splitlines()
    names = names or [f"(passo fuori dai test) {check}"]
    again: list[str] = []
    for name in names:
        key = name.replace("|", "\\|")
        row = next((i for i, ln in enumerate(lines) if ln.startswith("|") and _cells(ln)[0] == key), None)
        if row is None:
            lines.append(f"| {key} | {date} | {check} |  |")
            continue
        again.append(name)
        cells = _cells(lines[row]) + [""] * 4
        dates, checks = _join(cells[1].split(","), date), _join(cells[2].split(","), check)
        lines[row] = f"| {cells[0]} | {dates} | {checks} | {cells[3]} |"
    return "\n".join(lines) + "\n", again


def _git(args: list[str], cwd: Path | None) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None


def _rc(args: list[str], cwd: Path | None) -> int | None:
    r = _git(args, cwd)
    return None if r is None else r.returncode


def update_parent(commit: str, main_ref: str, cwd: Path | None = None) -> str | None:
    """Il genitore dal lato della PR se `commit` è un'unione di `main` fatta da git senza conflitti e senza nulla di
    scritto a mano: due genitori, uno dentro `main_ref` e l'altro no, e l'albero dell'unione uguale a quello che git
    ricalcola (`merge-tree`). Altrimenti None."""
    if not re.fullmatch(r"[0-9a-f]{7,64}", commit):
        return None
    ps = _git(["rev-list", "--parents", "-n", "1", commit], cwd)
    parts = ps.stdout.split() if ps and ps.returncode == 0 else []
    if len(parts) != 3:
        return None
    for mine, main in ((parts[1], parts[2]), (parts[2], parts[1])):
        if _rc(["merge-base", "--is-ancestor", main, main_ref], cwd) != 0:
            continue
        if _rc(["merge-base", "--is-ancestor", mine, main_ref], cwd) != 1:
            continue
        tree = _git(["merge-tree", "--write-tree", mine, main], cwd)
        have = _git(["rev-parse", f"{parts[0]}^{{tree}}"], cwd)
        if tree and have and tree.returncode == 0 and have.returncode == 0 and \
                tree.stdout.split()[:1] == have.stdout.split()[:1]:
            return mine
    return None


def e2e_status(check_runs: list[dict]) -> str | None:
    """Esito degli E2E di un commit: «ok» se tutte le 6 parti (2 SO x 3) hanno un «3 giri» o un aggiornamento pulito
    verde, «ko» se una è rossa, None se manca qualcosa o non c'è un giro completo."""
    full: dict[str, str] = {}
    for c in check_runs:
        name = c.get("name") or ""
        if name.startswith("E2E ") and _is_full(name):
            full[_base(name)] = _norm({"name": name, "status": "COMPLETED",
                                       "conclusion": (c.get("conclusion") or "").upper()})[1]
    if "ko" in full.values():
        return "ko"
    return "ok" if sum(v == "ok" for v in full.values()) >= 6 else None


def laps(head: str, main_ref: str, status: Callable[[str], str | None], cwd: Path | None = None,
         depth: int = 10) -> str:
    """«1» solo se `head` risale, per aggiornamenti puliti di main, a un commit con gli E2E completi verdi (`status`
    dà «ok», «ko» o None per un commit senza esito: allora si guarda più indietro). Qualunque dubbio: «3»."""
    cur = head
    for _ in range(depth):
        parent = update_parent(cur, main_ref, cwd)
        if parent is None:
            return "3"
        state = status(parent)
        if state == "ok":
            return "1"
        if state == "ko":
            return "3"
        cur = parent
    return "3"


def _gh_status(sha: str) -> str | None:
    try:
        # CONTROLLI_PR_GH: comando al posto di `gh` (solo per le prove: su Windows un gh finto è uno script bash)
        out = subprocess.run([*shlex.split(os.environ.get("CONTROLLI_PR_GH", "gh")), "api", f"repos/{{owner}}/{{repo}}/commits/{sha}/check-runs?per_page=100",
                              "--jq", "[.check_runs[] | {name, conclusion}]"],
                             capture_output=True, text=True, check=True, timeout=60).stdout
        return e2e_status(json.loads(out or "[]"))
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def _gh_check_runs(sha: str) -> list[dict] | None:
    """Tutti i check-run del commit (anche di altri eventi, es. un lancio a mano); None se `gh api` fallisce."""
    jq = ("[.check_runs[] | {id, name, status, conclusion, details_url, head_sha, started_at, "
          "app: (.app.slug // \"\")}]")
    try:
        out = subprocess.run([*shlex.split(os.environ.get("CONTROLLI_PR_GH", "gh")), "api",
                              f"repos/{{owner}}/{{repo}}/commits/{sha}/check-runs?per_page=100", "--paginate",
                              "--jq", jq], capture_output=True, text=True, check=True, timeout=120).stdout
        found: list[dict] = []
        dec = json.JSONDecoder()
        pos = 0
        while True:  # con --paginate le pagine arrivano una dopo l'altra: un array per pagina
            while pos < len(out) and out[pos].isspace():
                pos += 1
            if pos >= len(out):
                return found
            page, pos = dec.raw_decode(out, pos)
            found.extend(page)
    except (OSError, subprocess.SubprocessError, ValueError, TypeError):
        return None


def commit_checks(check_runs: list[dict] | None, sha: str, known: list[dict] | None = None) -> list[dict]:
    """I check-run del commit di testa che il rollup della PR non mostra (lancio a mano): solo GitHub Actions, solo lo
    stesso `sha`, solo i controlli pesanti già conclusi (non saltati) e per ogni nome la corsa più recente. Nel formato
    del rollup: `verdict` li somma e vale lo stato peggiore, quindi possono solo aggiungere verdi mancanti o rossi.
    `known`: il rollup stesso; ciò che vi compare già (stesso nome e stesso run) non si somma, o `_dedupe` lo
    conterebbe due volte."""
    seen = {(n, r) for n, _, r in map(_norm, known or [])}
    latest: dict[str, dict] = {}
    for c in check_runs or []:
        name = c.get("name") or ""
        if (c.get("head_sha") != sha or c.get("app") != "github-actions" or not name.startswith(HEAVY)
                or c.get("status") != "completed" or (c.get("conclusion") or "") == "skipped"):
            continue
        prev = latest.get(name)
        if prev is None or (c.get("started_at") or "", c.get("id") or 0) > (prev.get("started_at") or "", prev.get("id") or 0):
            latest[name] = c
    extra = [{"__typename": "CheckRun", "name": n, "status": "COMPLETED", "conclusion": (c.get("conclusion") or "").upper(),
              "detailsUrl": c.get("details_url") or ""} for n, c in latest.items()]
    return [c for c in extra if (c["name"], _norm(c)[2]) not in seen]


def _out(text: str) -> None:
    sys.stdout.write(text + "\n")


def main(argv: list[str]) -> int:
    # Windows: niente cp1252 nelle pipe di Git Bash (», è, ›) e niente CRLF in uscita (`read -r` terrebbe il `\\r`).
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", newline="\n")  # type: ignore[union-attr]
    cmd = argv[0] if argv else ""
    if cmd == "tipo":
        _out(kind(*argv[1:3]) if len(argv) == 3 else "codice")
        return 0
    if (cmd == "esito" and len(argv) == 2) or cmd == "runs":
        try:
            data = json.loads(sys.stdin.read() or "{}")
            rollup, draft = data.get("statusCheckRollup") or [], data.get("isDraft") is True
            sha = data.get("headRefOid")
            if cmd == "esito" and rollup and isinstance(sha, str) and sha:  # senza rollup resta «nessun controllo»
                rollup = rollup + commit_checks(_gh_check_runs(sha), sha, rollup)
        except (ValueError, AttributeError):
            rollup, draft = [], False
        _out(verdict(rollup, docs=argv[1] == "documenti", draft=draft) if cmd == "esito" else "\n".join(runs(rollup)))
        return 0
    if cmd == "giri":
        _out(laps(argv[2], argv[1], _gh_status) if len(argv) == 3 else "3")
        return 0
    if cmd == "nomi":
        _out("\n".join(failed_names(sys.stdin.read())))
        return 0
    if cmd == "annota" and len(argv) == 4:
        path = Path(argv[1])
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        names = [n.strip() for n in sys.stdin.read().splitlines() if n.strip()]
        new, again = annotate(old, names, argv[2], argv[3])
        path.write_text(new, encoding="utf-8", newline="\n")
        _out("\n".join(again))
        return 0
    _out(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
