"""`scripts/controlli_pr.py` (mini-tappa «Processo più veloce ed economico»): quali PR toccano solo i documenti, quando
`unisci-tappa.sh` può unire o rilanciare, nomi dei test falliti dai log e tabella dei test instabili. Solo dati finti."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tests.updates.gitrepo import git, make_repos

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "controlli_pr.py"
spec = importlib.util.spec_from_file_location("controlli_pr", SCRIPT)
assert spec and spec.loader
cpr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cpr)

RUN = "https://github.com/o/r/actions/runs/{}/job/1"
SISTEMI = ("ubuntu-latest", "windows-latest")
HEAVY = ([f"Backend, tipi, lint e build ({os})" for os in SISTEMI]
         + [f"Backend, test e mutazioni ({os}, parte {p}/3)" for os in SISTEMI for p in (1, 2, 3)]
         + [f"E2E {os} (parte {p}/3, 3 giri)" for os in SISTEMI for p in (1, 2, 3)])


def _check(name: str, conclusion: str | None = "SUCCESS", status: str = "COMPLETED", run: int = 11) -> dict:
    return {"__typename": "CheckRun", "name": name, "status": status, "conclusion": conclusion,
            "detailsUrl": RUN.format(run), "workflowName": "Verifica"}


def _code(**changed: str) -> list[dict]:
    """PR di codice: tipo, documenti e i 14 controlli pesanti; `changed` cambia la conclusione di uno per nome."""
    names = ["Tipo di modifica", "Documenti", *HEAVY]
    return [_check(n, changed.get(n, "SUCCESS")) for n in names]


DOCS = [_check("Tipo di modifica"), _check("Documenti"),
        _check("Backend, tipi, lint e build (${{ matrix.os }})", "SKIPPED"),
        _check("Backend, test e mutazioni (${{ matrix.os }}, parte ${{ matrix.parte }}/3)", "SKIPPED"),
        _check("E2E ${{ matrix.os }} (parte ${{ matrix.parte }}/3, ${{ github.event.pull_request.draft == true && '1 giro' || '3 giri' }})", "SKIPPED")]


# --- tipo di modifica ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("paths", [
    ["docs/roadmap.md"], ["README.md", "AGENTS.md", "CLAUDE.md"], [".claude/agents/esecutore-tappa.md"],
    [".claude/settings.json", "docs/design/mockup.html"], ["third_party/x/README.md"],
])
def test_only_documents(paths: list[str]) -> None:
    assert cpr.only_documents(paths)


@pytest.mark.parametrize("paths", [
    [], ["docs/roadmap.md", "backend/searchjob/main.py"], ["roles/analista/system.md"],
    ["backend/searchjob/cv/templates/privacy_clause.it.md"], ["frontend/src/vendor/leaflet/SOURCE.md"],
    [".github/workflows/check.yml"], ["scripts/check.sh"], ["catalog/fonti.md"], ["docs.py"], ["docs"],
])
def test_code_or_unknown_runs_everything(paths: list[str]) -> None:
    assert not cpr.only_documents(paths)  # falso positivo: un .md dell'app o un nome simile non è «documento»


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    app, _ = make_repos(tmp_path)
    git(app, "checkout", "-q", "-b", "pr")
    return app


def _commit(repo: Path, msg: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", msg)


def test_kind_from_git_documents_with_non_ascii_names(repo: Path) -> None:
    (repo / "docs").mkdir()
    (repo / "docs" / "perché è così.md").write_text("ok\n", encoding="utf-8")
    _commit(repo, "documento")
    assert cpr.kind("main", "pr", cwd=repo) == "documenti"


def test_kind_from_git_rename_of_code_into_docs_is_code(repo: Path) -> None:
    git(repo, "checkout", "-q", "main")
    (repo / "app.py").write_text("x = 1\n" * 20, encoding="utf-8")
    _commit(repo, "codice")
    git(repo, "checkout", "-q", "-B", "pr")
    (repo / "docs").mkdir()
    git(repo, "mv", "app.py", "docs/app.md")
    _commit(repo, "spostato")
    assert cpr.kind("main", "pr", cwd=repo) == "codice"


@pytest.mark.parametrize(("base", "head"), [("main", "pr"), ("main", "non-esiste"), ("", "")])
def test_kind_fails_safe_to_code(repo: Path, base: str, head: str) -> None:
    assert cpr.kind(base, head, cwd=repo) == "codice"  # diff vuoto o git che fallisce: si esegue tutto


def test_kind_cli_never_fails(tmp_path: Path) -> None:
    out = subprocess.run([sys.executable, "-I", str(SCRIPT), "tipo", "a", "b"], cwd=tmp_path, capture_output=True,
                         text=True, check=False)
    assert out.returncode == 0 and out.stdout.strip() == "codice"


@pytest.mark.parametrize("cmd", [["runs"], ["esito", "codice"], ["nomi"], ["annota", "t.md", "05/12/2026", "E2E"]])
def test_cli_output_has_no_carriage_return(tmp_path: Path, cmd: list[str]) -> None:
    """In `unisci-tappa.sh` un `\\r` resta nelle righe lette con `read -r` (su Windows `gh run view` dà 404)."""
    text = json.dumps({"statusCheckRollup": _code()}) if cmd[0] in ("runs", "esito") else "FAILED t.py::test_a\n"
    if cmd[0] == "annota":  # il test c'è già: lo stampa
        (tmp_path / "t.md").write_text("| t.py | 01/12/2026 | E2E |  |\n", encoding="utf-8")
        text = "t.py\n"
    out = subprocess.run([sys.executable, "-I", str(SCRIPT), *cmd], cwd=tmp_path, input=text.encode(),
                         capture_output=True, check=True, timeout=60).stdout
    assert out.endswith(b"\n") and b"\r" not in out


# --- esito dei controlli ------------------------------------------------------------------------------------------

def test_code_pr_all_green_merges() -> None:
    assert cpr.verdict(_code(), docs=False) == "unisci 14/14"


def test_two_runs_on_same_head_merge_and_worst_state_counts() -> None:
    second = [_check(c["name"], run=22) for c in _code()]
    assert cpr.verdict(_code() + second, docs=False) == "unisci 14/14"
    red = [*_code(), *second[:-1], _check(second[-1]["name"], "FAILURE", run=22)]
    assert cpr.verdict(red, docs=False).startswith(("no ", "rilancia"))


def test_draft_pr_with_one_round_never_merges() -> None:
    draft = [_check(n.replace("3 giri", "1 giro")) for n in HEAVY]  # PR in bozza: tutto verde ma con 1 solo giro
    assert cpr.verdict(draft, docs=False).startswith("no ")
    assert cpr.verdict([_check(n) for n in HEAVY], docs=False) == "unisci 14/14"


def test_docs_pr_with_skipped_jobs_merges() -> None:
    assert cpr.verdict(DOCS, docs=True) == "unisci solo documenti"


def test_code_pr_with_skipped_jobs_never_merges() -> None:
    assert cpr.verdict(DOCS, docs=False).startswith("no ")  # la CI ha saltato per errore: unisci-tappa non si fida


@pytest.mark.parametrize("rollup", [
    [], DOCS[:2], DOCS[1:], [c for c in DOCS if "Documenti" not in c["name"]],
    [c for c in DOCS if "E2E" not in c["name"]],
    [*DOCS[:3], _check(DOCS[3]["name"], None, "QUEUED")],
])
def test_docs_pr_missing_or_pending_checks_never_merge(rollup: list[dict]) -> None:
    assert cpr.verdict(rollup, docs=True).startswith("no ")


@pytest.mark.parametrize("rollup", [
    _code()[:-1],  # un controllo mancante
    [*_code()[:-1], _check(HEAVY[-1], None, "IN_PROGRESS")],
    [*_code()[:-1], _check(HEAVY[-1], None, "QUEUED")],
    [*_code(), _check(HEAVY[0])],  # doppione: 9 pesanti
    [*_code()[:-1], {"__typename": "StatusContext", "context": "x", "state": "PENDING"}],
    _code(**{HEAVY[0]: "SKIPPED"}), _code(**{HEAVY[0]: "NEUTRAL"}),
])
def test_code_pr_missing_pending_or_odd_checks_never_merge(rollup: list[dict]) -> None:
    assert not cpr.verdict(rollup, docs=False).startswith("unisci")  # NEUTRAL è un rosso: al più un rilancio


def test_one_red_with_everything_else_green_is_rerun() -> None:
    rollup = _code(**{HEAVY[4]: "FAILURE"})
    rollup[6]["detailsUrl"] = RUN.format(4242)
    assert cpr.verdict(rollup, docs=False) == f"rilancia 4242 {HEAVY[4]}"


@pytest.mark.parametrize("rollup", [
    _code(**{HEAVY[0]: "FAILURE", HEAVY[3]: "FAILURE"}),  # due rossi
    [*_code(**{HEAVY[0]: "FAILURE"})[:-1], _check(HEAVY[-1], None, "IN_PROGRESS")],  # rosso più uno in corso
    _code(**{HEAVY[0]: "FAILURE"})[:-1],  # rosso più uno mancante
])
def test_no_rerun_unless_exactly_one_red_and_the_rest_mergeable(rollup: list[dict]) -> None:
    assert cpr.verdict(rollup, docs=False).startswith("no ")


def test_red_without_run_is_not_rerun() -> None:
    rollup = _code(**{HEAVY[4]: "FAILURE"})
    rollup[6]["detailsUrl"] = "https://example.com/stato"  # controllo esterno: niente run da rilanciare
    assert cpr.verdict(rollup, docs=False) == f"no controlli rossi: {HEAVY[4]}"


def test_runs_of_the_checks_without_duplicates() -> None:
    rollup = [_check("a", run=5), _check("b", run=7), _check("c", run=5),
              {"__typename": "StatusContext", "context": "x", "state": "SUCCESS"}]
    assert cpr.runs(rollup) == ["5", "7"]


def test_cancelled_counts_as_red() -> None:
    assert cpr.verdict(_code(**{HEAVY[1]: "CANCELLED"}), docs=False).startswith("rilancia 11 ")


# --- nomi dei test falliti dai log --------------------------------------------------------------------------------

PYTEST_LOG = (
    "Backend (windows-latest)\tcheck.sh senza E2E\t2026-12-05T09:07:19Z FAILED tests/catalog/test_x.py::test_a - "
    "AssertionError: assert 1 == 2\n"
    "Backend (windows-latest)\tcheck.sh senza E2E\t2026-12-05T09:07:19Z 1 failed, 3361 passed in 200s\n")
PW_LOG = (
    "E2E windows-latest (giro 1)\tUNKNOWN STEP\t2026-12-04T19:00:05Z [111/238] [chromium] › tests\\mappa.spec.ts:71:1"
    " › mappa: punti\n"
    "E2E windows-latest (giro 1)\tUNKNOWN STEP\t2026-12-04T19:01:05Z   1) [chromium] › tests\\manutenzione.spec.ts:30:1"
    " › la pulizia | senza conferma ──────────\n"
    "E2E windows-latest (giro 1)\tUNKNOWN STEP\t2026-12-04T19:01:05Z     Error: page.goto: net::ERR_NO_BUFFER_SPACE\n"
    "E2E windows-latest (giro 1)\tUNKNOWN STEP\t2026-12-04T19:02:05Z   1) [chromium] › tests\\manutenzione.spec.ts:30:1"
    " › la pulizia | senza conferma ──────────\n")


def test_failed_names_from_pytest_and_playwright_logs() -> None:
    assert cpr.failed_names(PYTEST_LOG) == ["tests/catalog/test_x.py::test_a"]
    assert cpr.failed_names(PW_LOG) == ["tests/manutenzione.spec.ts › la pulizia | senza conferma"]
    assert cpr.failed_names("errore di rete durante l'installazione\n") == []


# --- tabella dei test instabili -----------------------------------------------------------------------------------

def test_annotate_new_then_repeated() -> None:
    text, again = cpr.annotate("", ["tests/a.py::test_b", "x › titolo | con barra"], "05/12/2026", "E2E w (giro 1)")
    assert again == [] and "| tests/a.py::test_b | 05/12/2026 | E2E w (giro 1) |  |" in text
    assert "x › titolo \\| con barra" in text
    text2, again2 = cpr.annotate(text, ["tests/a.py::test_b"], "07/12/2026", "Backend (ubuntu-latest)")
    assert again2 == ["tests/a.py::test_b"]
    assert "| tests/a.py::test_b | 05/12/2026, 07/12/2026 | E2E w (giro 1), Backend (ubuntu-latest) |  |" in text2
    assert text2.count("tests/a.py::test_b") == 1


def test_annotate_keeps_known_cause_and_other_rows() -> None:
    start, _ = cpr.annotate("", ["t1"], "01/12/2026", "c")
    start = start.replace("| t1 | 01/12/2026 | c |  |", "| t1 | 01/12/2026 | c | porta occupata |")
    text, again = cpr.annotate(start, ["t2", "t1"], "02/12/2026", "c")
    assert again == ["t1"] and "| t1 | 01/12/2026, 02/12/2026 | c | porta occupata |" in text and "| t2 |" in text


def test_annotate_without_test_names_records_the_check() -> None:
    text, again = cpr.annotate("", [], "05/12/2026", "E2E u (giro 2)")
    assert again == [] and "| (passo fuori dai test) E2E u (giro 2) | 05/12/2026 |" in text


def _short(name: str, conclusion: str = "SUCCESS") -> dict:
    return _check(name.replace("3 giri", "1 giro"), conclusion, run=22)


def test_ready_pr_with_draft_and_full_runs_merges() -> None:
    """#206: bozza passata a pronta, E2E «1 giro» e «3 giri» sulla stessa head: contano solo i «3 giri»."""
    e2e = [n for n in HEAVY if n.startswith("E2E ")]
    rollup = _code() + [_short(n) for n in e2e]
    assert cpr.verdict(rollup, docs=False, draft=False) == "unisci 14/14"
    red_short = _code() + [_short(n, "FAILURE" if i == 0 else "SUCCESS") for i, n in enumerate(e2e)]
    assert cpr.verdict(red_short, docs=False) == "unisci 14/14"  # «1 giro» rosso ignorato: c'è il «3 giri» verde


def test_missing_full_round_is_refused_and_names_the_part() -> None:
    e2e = [n for n in HEAVY if n.startswith("E2E ")]
    rollup = [_check(n) for n in HEAVY if n != e2e[1]] + [_short(e2e[1])]
    why = cpr.verdict(rollup, docs=False, draft=False)
    assert why.startswith("no ") and "bozza" not in why and "parte 2/3" in why
    assert "bozza" in cpr.verdict(rollup, docs=False, draft=True)
    red_full = _code(**{e2e[1]: "FAILURE"}) + [_short(e2e[1])]  # 3 giri rosso: il «1 giro» verde non lo sostituisce
    assert not cpr.verdict(red_full, docs=False).startswith("unisci")
