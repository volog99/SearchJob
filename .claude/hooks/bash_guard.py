#!/usr/bin/env python3
"""Hook PreToolUse su Bash e PowerShell: ferma i comandi che hanno già causato errori (numeri di
`docs/ottimizzazione/errori.md`).

Uscita 2 = comando bloccato, il motivo va all'assistente. Qualunque problema del hook stesso lascia passare.
Si guarda solo la struttura del comando: il testo tra virgolette e negli heredoc non conta come comando (salvo
quello dato a `powershell`/`pwsh`/`cmd`, che è il comando vero).
Regole controllate: esito dei controlli prima di un commit (30, 256, 257, 626), `cat > /dev/null` (673, 701),
`ruff format` (78), `sed -i` (230, 370), file generati enormi (228, 295, 617), script di avvio in pipe (192),
`gh pr checks --watch` (372, 399), `gh pr merge` e `gh api .../merge` a mano (M-1), `pr.md` (577), `python -` dopo `||` (655), script Python con barre rovesciate
(90, 330, 624, 692), riscritture CRLF (470, 640) e, in Bash e PowerShell, giunzioni e collegamenti simbolici dentro
`.claude/worktrees/` (`New-Item -ItemType Junction|SymbolicLink`, `mklink /J|/D`, `ln -s`; errori-collaudo, che
sostituisce la regola della 579). In PowerShell vale solo quest'ultima. `mutazioni.py` (923, 1100): mai in primo piano
(`run_in_background` non vero) e, in Bash, mai sotto `timeout`.
Test: `backend/tests/scripts/test_hooks.py`.
"""
import json
import re
import sys

_HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)(\w+)\1")  # non `<<<`
_PYTHON = re.compile(r"^(?:\S*[/\\])?(?:python3?(?:\.exe)?|py)$")
_WRAPPERS = {"timeout", "env", "nohup", "bash", "sh", "uv", "run", "uvx", "time", "exec"}
# programmi il cui esito conta prima di un commit; per alcuni solo con certi sottocomandi (i formattatori no)
_CHECKS = {"pytest", "mypy", "mypy.sh", "quick.sh", "check.sh", "prepr.sh", "e2e.sh", "tsc"}
_SUBCOMMANDS = {"ruff": {"check"}, "biome": {"check", "lint", "ci"}, "alembic": {"check"},
                "bun": {"lint", "test", "test:unit", "typecheck", "build"}}
_LEADING = {"!", "if", "then", "do", "else", "while", "bunx", "npx"}
_SED_S = re.compile(r"(?<![\w.\-])s([/|#,:@!])((?:\\.|(?!\1)[^\\])*)\1((?:\\.|(?!\1)[^\\])*)\1")
_CONDITION = {"if", "elif", "while", "until"}
_COMMIT = re.compile(r"\bgit (-C \S+ )?(commit|push)\b|\bcommit\.sh\b")
_PIPEFAIL = re.compile(r"set -[a-z]*o pipefail")
_WORKTREE = re.compile(r"\.claude[\\/]+worktrees\b")
# `ni` è l'alias PowerShell di New-Item; in Git Bash `/J` si scrive `//J`; le opzioni di `ln` in qualunque ordine
_LINK = re.compile(r"\b(?:New-Item|ni)\b[^;|\n]*?-(?:Item)?Type[\s:]+['\"]?(?:Junction|SymbolicLink)\b"
                   r"|\bmklink(?:\.exe)?\s+/+[JD]\b"
                   r"|(?:^|[\s;&|(])ln(?:\s+-\S+)*?\s+(?:-[a-zA-Z]*s[a-zA-Z]*|--symbolic)(?=\s|$)", re.I)
_GH_MERGE = re.compile(r"(?:^|[\s;&|(])gh(?:\s+-{1,2}\S+(?:\s+[^-\s]\S*)?)*\s+pr\s+merge\b")
_GH_API = re.compile(r"(?:^|[\s;&|(])gh\s+api\b")
_PUT = re.compile(r"(?:-X|--method)[\s=]*['\"]?PUT\b", re.IGNORECASE)
MERGE_PROBLEM = ("Usa scripts/unisci-tappa.sh <n>: controlla CI, controlli in attesa e corsa pronta prima di unire "
                 "(M-1)")
_TOKEN = re.compile(r"(?:[^\s'\"]|'[^']*'|\"(?:\\.|[^\"\\])*\")+")
# opzioni che prendono un valore, per programma: `-s` è un segnale per `timeout`, non per python
_VALUE_OPTIONS = {"timeout": ("-k", "--kill-after", "-s", "--signal"), "env": ("-u",),
                  **dict.fromkeys(("uv", "run", "uvx"), ("--directory", "--project", "--with", "--python", "-p"))}
_IMPORT_MUTATIONS = re.compile(r"(?:^|;)[ \t]*(?:import[ \t]+(?:[\w.]+[ \t]*,[ \t]*)*mutazioni\b(?:[ \t]+as[ \t]+(\w+))?"
                               r"|from[ \t]+mutazioni[ \t]+import[ \t]+([^;\n]+))", re.M)
MUTATION_PROBLEM = ("`mutazioni.py` mai sotto `timeout` né in primo piano: ucciso, lascia sorgenti mutati. Lancialo "
                    "con `run_in_background`, senza `timeout`, e dopo un'interruzione guarda `git status` "
                    "(regole 923, 1100)")
_SHELLS = re.compile(r"^(?:powershell|pwsh|cmd)(?:\.exe)?$", re.I)
LINK_PROBLEM = ("nei worktree (`.claude/worktrees/`) niente giunzioni o collegamenti simbolici verso la cartella "
                "principale: rimuovendo il worktree si cancella anche ciò a cui puntano. Serve il frontend? `bun install` "
                "nel worktree, oppure lascia il controllo alla CI (errori-collaudo, sostituisce la regola della 579)")


def links_in_worktree(command: str, cwd: str = "") -> bool:
    """Il comando (Bash o PowerShell) crea una giunzione o un collegamento simbolico e la sessione è in un worktree
    o lo nomina. Il testo tra virgolette conta solo se va a `cmd`/`powershell`/`pwsh` (messaggi di commit e di PR no);
    una parola sola tra virgolette (`-ItemType "Junction"`) resta parola."""
    if not _WORKTREE.search(cwd) and not _WORKTREE.search(command):
        return False
    for segment, _ in split(re.sub(r"(['\"])([\w-]+)\1", r"\2", command))[0]:
        words = _bare(segment).lstrip("({ ").split()
        shell = bool(words) and bool(_SHELLS.match(words[0].rsplit("/", 1)[-1]))
        if _LINK.search(segment if shell else _bare(segment)):
            return True
    return False


def split(command: str) -> tuple[list[tuple[str, str]], list[str]]:
    """Pezzi del comando con l'operatore che li segue (`|`, `&&`, `||`, `;`) e corpi degli heredoc, nell'ordine."""
    bodies: list[str] = []
    lines, kept, i = command.replace("\r\n", "\n").split("\n"), [], 0
    while i < len(lines):
        line = lines[i]
        kept.append(line)
        i += 1
        for _, word in _heredocs(line):
            body = []
            while i < len(lines) and lines[i].strip() != word:
                body.append(lines[i])
                i += 1
            bodies.append("\n".join(body))
            i += 1
    text, parts, current, quote, j = "\n".join(kept), [], "", "", 0
    while j < len(text):
        c = text[j]
        if quote:
            current += c
            if c == "\\" and quote == '"' and j + 1 < len(text):
                current += text[j + 1]
                j += 1
            elif c == quote:
                quote = ""
        elif c in "'\"":
            quote = c
            current += c
        elif c == "\\" and j + 1 < len(text):
            current += "" if text[j + 1] == "\n" else text[j:j + 2]
            j += 1
        elif c in "|;\n" or (c == "&" and text[j + 1:j + 2] == "&"):
            op = text[j:j + 2] if text[j:j + 2] in ("||", "&&") else (";" if c == "\n" else c)
            parts.append((current.strip(), op))
            current = ""
            j += len(op) - 1
        else:
            current += c
        j += 1
    parts.append((current.strip(), ""))
    return [p for p in parts if p[0] or p[1] == "|"], bodies


def _bare(segment: str) -> str:
    """Il pezzo senza il testo tra virgolette."""
    return re.sub(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", "''", segment)


def _heredocs(segment: str) -> list[tuple[str, str]]:
    """Gli heredoc aperti dal pezzo (non quelli citati dentro una stringa, né `<<` dentro `$((…))`)."""
    quoted = r"(<<-?\s*)?('[^']*'|\"(?:\\.|[^\"\\])*\")"
    bare = re.sub(quoted, lambda m: m[0] if m[1] else "''", segment)
    return _HEREDOC.findall(re.sub(r"\(\(.*?\)\)", "", bare))


def _is_check(segment: str) -> bool:
    """Il pezzo esegue un controllo (programma e sottocomando), non lo nomina soltanto."""
    words = _bare(segment).lstrip("({ ").split()
    while words and (re.fullmatch(r"\w+=.*|-\S+|\d+[smh]?", words[0]) or words[0] in _WRAPPERS | _LEADING
                     or _PYTHON.match(words[0])):
        flag = words.pop(0)
        if flag in ("--directory", "--project") and words:
            words.pop(0)
    if not words:
        return False
    program = words[0].rsplit("/", 1)[-1]
    if program in _CHECKS:
        return True
    arguments = [w for w in words[1:] if not w.startswith("-")]
    wanted = _SUBCOMMANDS.get(program, set())
    return bool(wanted.intersection(arguments[:3] if program == "bun" else arguments[:1]))


def _program(segment: str) -> str:
    """Il programma eseguito, saltando assegnazioni e involucri (`timeout 600`, `uv run`, `bash`)."""
    for word in _bare(segment).lstrip("({ ").split():
        if re.fullmatch(r"\w+=.*|-\S+|\d+[smh]?", word) or word in _WRAPPERS:
            continue
        return word
    return ""


def _mutation_runs(command: str, timed: bool = False) -> list[bool]:
    """Le esecuzioni di `mutazioni.py` nel comando (anche `-m`, `run`/`main` chiamati in `-c`/heredoc e dentro `bash -c`):
    per ciascuna, se è sotto `timeout`. Nominarlo (grep, cat, git, pytest) non conta."""
    parts, bodies = split(command)
    runs, queue = [], list(bodies)
    for segment, _ in parts:
        body = "\n".join([queue.pop(0) for _ in _heredocs(segment) if queue])
        words = [re.sub(r"'([^']*)'|\"((?:\\.|[^\"\\])*)\"", lambda m: m[1] or m[2] or "", w)
                 for w in _TOKEN.findall(segment.lstrip("({ "))]
        under, program = timed, ""
        while words:
            word = words.pop(0)
            name = re.split(r"[/\\]", word)[-1].rstrip(")}")
            if name in _WRAPPERS | _LEADING:
                under, program = under or name == "timeout", name
                if name in ("bash", "sh"):
                    while words and words[0].startswith("-"):
                        if re.fullmatch(r"-[a-z]*c", words.pop(0)) and words:
                            runs += _mutation_runs(words[0], under)
                            words = []
                    if not words or words[0].startswith("<"):
                        runs += _mutation_runs(body, under)
            elif word in _VALUE_OPTIONS.get(program, ()):
                del words[:1]
            elif not re.fullmatch(r"\w+=.*|-\S+|\d+(\.\d+)?[smhd]?", word):
                if name == "mutazioni.py" or (_PYTHON.match(word) and _python_runs_mutations(words, body)):
                    runs.append(under)
                break
    return runs


def _python_runs_mutations(arguments: list[str], body: str) -> bool:
    """Gli argomenti di python (o il codice che riceve) eseguono `mutazioni`."""
    words = list(arguments)
    while words:
        word = words.pop(0)
        if word == "-c":
            return bool(words) and _code_runs_mutations(words[0])
        if word == "-m":
            return words[:1] == ["mutazioni"]
        if word in ("-X", "-W"):
            del words[:1]
        elif word == "-" or word.startswith("<"):
            break
        elif not word.startswith("-"):
            return re.split(r"[/\\]", word)[-1].rstrip(")}") == "mutazioni.py"
    return _code_runs_mutations(body)


def _code_runs_mutations(code: str) -> bool:
    """Il codice importa `mutazioni` e ne chiama `run` o `main`; leggerne `GUARDS` è lecito."""
    calls = []
    for alias, names in _IMPORT_MUTATIONS.findall(code):
        if names:
            calls += [rf"(?<![\w.]){given or name}" for name, given in re.findall(r"\b(run|main)\b(?:\s+as\s+(\w+))?", names)]
        else:
            calls.append(rf"\b{alias or 'mutazioni'}\.(?:run|main)")
    return any(re.search(call + r"\s*\(", code) for call in calls)


def _python_code(parts: list[tuple[str, str]], bodies: list[str]) -> list[str]:
    """Codice Python scritto dentro il comando: `-c "…"` e heredoc dati a python."""
    code, queue = [], list(bodies)
    for segment, _ in parts:
        python = bool(_PYTHON.match(_program(segment)))
        for _ in _heredocs(segment):
            body = queue.pop(0) if queue else ""
            if python:
                code.append(body)
        if python and (found := re.search(r"\s-c\s+('[^']*'|\"(?:\\.|[^\"\\])*\")", segment, re.S)):
            code.append(found[1][1:-1])
    return code


def _written_scripts(parts: list[tuple[str, str]], bodies: list[str]) -> list[str]:
    """Script Python con barre rovesciate scritti con `cat <<` ed eseguiti dallo stesso comando."""
    found, written, queue = [], [], list(bodies)
    for segment, _ in parts:
        words = _bare(segment).split()
        if _PYTHON.match(_program(segment)):
            found += [name for name in written if name in (w.rsplit("/", 1)[-1] for w in words)]
        for _ in _heredocs(segment):
            body = queue.pop(0) if queue else ""
            target = re.search(r">\s*['\"]?([^\s'\"<>]+\.py)", segment)
            if _program(segment) == "cat" and target and "\\" in body:
                written.append(target[1].rsplit("/", 1)[-1])
    return found


def _writes(code: str) -> list[str]:
    """Le chiamate di scrittura su file presenti nel codice."""
    return re.findall(r"\.write_text\([^\n]*|\.write_bytes\([^\n]*|\bopen\([^\n]*?,\s*(?:mode=)?['\"][wax]b?\+?['\"][^\n]*", code)


def _guards(parts: list[tuple[str, str]], i: int, commits: list[int]) -> bool:
    """Il pezzo è la condizione di un `if`/`while` e i commit che seguono stanno dentro il suo blocco: partono
    solo se il controllo riesce (con `until` e `!` il blocco parte quando fallisce, e resta fermato)."""
    words = _bare(parts[i][0]).split()
    if not words or words[0] not in _CONDITION - {"until"} or "!" in words:
        return False
    depth = 1
    for j in range(i + 1, len(parts)):
        first = (_bare(parts[j][0]).split() or [""])[0]
        depth += first in ("if", "while", "until", "for")
        depth -= first in ("fi", "done")
        if depth == 0 or first in ("else", "elif") and depth == 1:
            return not any(c >= j for c in commits)
    return True


def problems(command: str, cwd: str = "") -> list[str]:
    parts, bodies = split(command)
    found: list[str] = [LINK_PROBLEM] if links_in_worktree(command, cwd) else []
    pipefail = bool(_PIPEFAIL.search(command.split("<<")[0]))
    set_e = bool(re.search(r"(^|[;\n])\s*set -[a-z]*e", command))
    commits = [i for i, (s, _) in enumerate(parts) if _COMMIT.search(_bare(s))]

    for i, (segment, op) in enumerate(parts):
        bare, program = _bare(segment), _program(segment)
        # 30, 256, 257, 626: l'esito di un controllo si perde prima del commit
        if _is_check(segment) and any(c > i for c in commits) and not _COMMIT.search(bare):
            if op == "|" and not pipefail:
                found.append("l'esito di un controllo passa da una pipe e poi c'è un commit: usa `set -o pipefail;` "
                             "o lancia il commit dopo aver letto l'esito (regole 30, 257, 626)")
            elif op == ";" and not set_e and not _guards(parts, i, commits):
                found.append("dopo il controllo il commit parte anche se fallisce: usa `&&`, non `;` (regole 30, 256)")
        if re.search(r"\bmutate\.sh\b", bare) and re.search(r"\bbash -c\b", bare):
            inner = segment.split("bash -c", 1)[1]
            if re.search(r"\s\|\s", inner) and "pipefail" not in inner:
                found.append("il comando di mutate.sh non passa da una pipe senza `set -o pipefail` (regola 626)")
        # 673, 701: senza ingresso `cat` resta in attesa fino al timeout
        if re.fullmatch(r"cat\s*>\s*/dev/null", bare) and (i == 0 or parts[i - 1][1] != "|"):
            found.append("`cat > /dev/null` senza ingresso resta appeso: toglilo (regole 673, 701)")
        # 78: riscrive tutto il file
        if (program.rsplit("/", 1)[-1] == "ruff" and re.search(r"(^|\s)ruff\s+format\b", bare)
                and not re.search(r"\s--(check|diff)\b", bare)):
            found.append("`ruff format` riscrive tutto il file: usa `ruff check --fix` e guarda il diff (regola 78)")
        # 370, 230: sed che riscrive file
        if program == "sed" and re.search(r"\s(-[a-zA-Z]*i\S*|--in-place)(\s|$)", bare):
            # solo il testo nuovo di s/…/…/: `s/\r$//` (togliere i CRLF) è lecito
            if any(re.search(r"\\[\\ntr]", m[3]) for m in _SED_S.finditer(segment)):
                found.append("sed -i con \\n, \\t o \\\\ nel testo nuovo scrive caratteri veri: usa lo strumento Edit "
                             "(regola 370)")
            if re.search(r"(?:\s|-e\s*)['\"]?\d+(,(\d+|\$))?\s*[sdiac](?![a-zA-Z.])", segment):
                found.append("sed -i per numero di riga: usa un'ancora di testo o lo strumento Edit (regola 230)")
        # 228, 295, 617: righe da decine di KB nel contesto
        if program in ("grep", "rg") and re.search(r"(\.gen\.ts|openapi\.json)\b",
                                                   re.sub(r"--(exclude|glob)[= ]\S+|-g \S+", "", segment)):
            short = re.search(r"\s(-[a-zA-Z]*[oclq]\w*|--only-matching|--count|--quiet)\b", bare)
            piped = op == "|" and i + 1 < len(parts) and _program(parts[i + 1][0]) in ("cut", "wc")
            if not short and not piped:
                found.append("file generato con righe enormi: usa `grep -o` o `| cut -c1-200` (regole 228, 295)")
        # 192: i processi figli tengono aperta la pipe
        if op == "|" and re.search(r"(^|/)(start|avvio)\.sh$", program):
            found.append("uno script che avvia server in background non va in pipe: scrivi l'uscita su un file "
                         "(regola 192)")
        # 372, 399: --watch prima che i controlli siano registrati
        if program == "gh" and re.search(r"\bpr checks\b.*--watch", bare):
            found.append("usa `scripts/attendi-ci.sh <n>`: aspetta che i controlli siano registrati (regole 372, 399)")
        # M-1: l'unione passa dallo script, che controlla CI, controlli in attesa e corsa pronta
        if _GH_MERGE.search(bare) or (_GH_API.search(bare) and _PUT.search(segment) and re.search(r"/merge\b", segment)):
            found.append(MERGE_PROBLEM)
        # 577: bozza condivisa tra tappe
        if re.search(r"--body-file[= ]+['\"]?(\S*[/\\])?pr\.md\b", segment):
            found.append("la bozza della PR si chiama `pr-<tappa>.md`, non `pr.md` (regola 577)")
        # 655
        if op == "||" and _PYTHON.match(program) and re.search(r"\s-(\s|$)", bare) and i + 1 < len(parts) \
                and "<<" in parts[i + 1][0]:
            found.append("l'heredoc va solo al comando dopo `||`: il primo `python -` resta appeso; si scrive `py -3 -I - <<'EOF'` "
                         "(regola 655)")

    # 1100 (ricorrenza della 923): un processo ucciso non ripristina i sorgenti
    if any(_mutation_runs(command)):
        found.append(MUTATION_PROBLEM)

    # 692, 693, 698: lo script di modifica scritto nel comando perde le barre rovesciate come un heredoc diretto
    if _written_scripts(parts, bodies):
        found.append("script Python con barre rovesciate scritto con `cat <<` ed eseguito nello stesso comando: "
                     "scrivilo con Write (regole 624, 692)")

    for code in _python_code(parts, bodies):
        writes = _writes(code)
        if not writes:
            continue
        # 90, 291, 330, 391, 601, 614, 624, 646
        if "\\" in code:
            found.append("codice Python con barre rovesciate che scrive file, dentro il comando: usa Write/Edit o un "
                         "file .py (regole 90, 330, 624)")
        # 470, 536, 553, 618, 640: su Windows la riscrittura in modo testo cambia le fine riga
        rewrites = re.search(r"\.read_text\(|\.read\(\)", code)
        if rewrites and any(not re.search(r"newline=|write_bytes|['\"][wax]\+?b|b\+?['\"]", w) for w in writes):
            found.append("riscrittura di un file in modo testo: su Windows diventa CRLF; usa read_bytes/write_bytes "
                         "o newline=\"\" (regole 470, 640)")
    return list(dict.fromkeys(found))


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        command, cwd = payload["tool_input"]["command"], str(payload.get("cwd") or "")
        if payload.get("tool_name") == "PowerShell":  # le altre regole sono della sintassi di Bash
            found = [LINK_PROBLEM] if links_in_worktree(command, cwd) else []
        else:
            found = problems(command, cwd)
        # lo strumento uccide i comandi lunghi in primo piano
        if payload["tool_input"].get("run_in_background") is not True and _mutation_runs(command):
            found = list(dict.fromkeys([*found, MUTATION_PROBLEM]))
    except Exception:  # un guasto del hook non ferma il lavoro
        return 0
    if not found:
        return 0
    sys.stderr.write("Comando fermato (errori già successi):\n- " + "\n- ".join(found) + "\n")
    return 2


if __name__ == "__main__":
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
