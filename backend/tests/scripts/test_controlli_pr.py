"""`scripts/controlli_pr.py` (mini-tappa «Processo più veloce ed economico»): quali PR toccano solo i documenti, quando
`unisci-tappa.sh` può unire o rilanciare, nomi dei test falliti dai log e tabella dei test instabili. Solo dati finti."""

import importlib.util
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from tests.updates.gitrepo import IDENTITY, git, make_repos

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


# --- E2E 1 giro dopo un aggiornamento pulito di main (decisione del capo, 07/12/2026) ---------------------------------

FAST = "1 giro, aggiornamento pulito"
DOCS_OK = DOCS[:2] + [dict(c, conclusion="SKIPPED") for c in DOCS[2:]]


def _fast_rollup(red: bool = False) -> list[dict]:
    out = [_check("Tipo di modifica"), _check("Documenti")]
    for n in HEAVY:
        last = n == HEAVY[-1]
        out.append(_check(n.replace("3 giri", FAST), "FAILURE" if red and last else "SUCCESS", run=11 + last)
                   if n.startswith("E2E ") else _check(n))
    return out


def test_fast_e2e_after_clean_update_is_a_valid_gate() -> None:
    assert cpr.verdict(_fast_rollup(), docs=False) == "unisci 14/14"
    assert not cpr.verdict(_fast_rollup(red=True), docs=False).startswith("unisci")


def test_plain_one_round_is_still_not_a_gate_even_with_a_similar_name() -> None:
    odd = [_check(n.replace("3 giri", "1 giro, pulito")) for n in HEAVY]  # solo il testo esatto vale
    assert cpr.verdict(odd, docs=False).startswith("no ")


def test_draft_never_merges_even_if_checks_look_full() -> None:
    assert cpr.verdict(_code(), docs=False, draft=True).startswith("no ")
    assert cpr.verdict(DOCS_OK, docs=True, draft=True).startswith("no ")


def _merge_repo(tmp_path: Path, hand_edit: bool = False, conflict: bool = False) -> tuple[Path, str, str]:
    """main avanza, il ramo `pr` ha un suo commit e poi unisce main: (repo, merge, commit del ramo prima dell'unione)."""
    app, _ = make_repos(tmp_path)
    git(app, "checkout", "-q", "-b", "pr")
    (app / "mio.txt").write_text("mio\n", encoding="utf-8")
    if conflict:
        (app / "LEGGIMI.txt").write_text("versione PR\n", encoding="utf-8")
    _commit(app, "Lavoro della PR")
    before = git(app, "rev-parse", "HEAD")
    git(app, "checkout", "-q", "main")
    (app / "altro.txt").write_text("altro\n", encoding="utf-8")
    if conflict:
        (app / "LEGGIMI.txt").write_text("versione main\n", encoding="utf-8")
    _commit(app, "Novita su main")
    git(app, "update-ref", "refs/remotes/origin/main", "main")
    git(app, "checkout", "-q", "pr")
    # con un conflitto git esce con 1 e lascia l'unione a metà: è voluto (il test la «risolve a mano»)
    subprocess.run(["git", *IDENTITY, "-C", str(app), "merge", "-q", "--no-ff", "--no-commit", "main"],
                   capture_output=True)
    if conflict:
        (app / "LEGGIMI.txt").write_text("risolto a mano\n", encoding="utf-8")
    if hand_edit:
        (app / "mio.txt").write_text("cambiato nell'unione\n", encoding="utf-8")
    git(app, "add", "-A")
    git(app, "commit", "-q", "-m", "Unione di main")
    return app, git(app, "rev-parse", "HEAD"), before


def _status(table: dict[str, str | None]):
    return lambda sha: table.get(sha)


def test_clean_merge_of_main_after_green_full_run_gives_one_round(tmp_path: Path) -> None:
    app, merge, before = _merge_repo(tmp_path)
    assert cpr.update_parent(merge, "origin/main", cwd=app) == before
    assert cpr.laps(merge, "origin/main", _status({before: "ok"}), cwd=app) == "1"


@pytest.mark.parametrize("state", [None, "ko"])
def test_no_previous_green_run_gives_three_rounds(tmp_path: Path, state: str | None) -> None:
    app, merge, before = _merge_repo(tmp_path)
    assert cpr.laps(merge, "origin/main", _status({before: state}), cwd=app) == "3"


def test_hand_edit_in_the_merge_gives_three_rounds(tmp_path: Path) -> None:
    app, merge, before = _merge_repo(tmp_path, hand_edit=True)
    assert cpr.update_parent(merge, "origin/main", cwd=app) is None
    assert cpr.laps(merge, "origin/main", _status({before: "ok"}), cwd=app) == "3"


def test_conflict_resolved_by_hand_gives_three_rounds(tmp_path: Path) -> None:
    app, merge, before = _merge_repo(tmp_path, conflict=True)
    assert cpr.laps(merge, "origin/main", _status({before: "ok"}), cwd=app) == "3"


def test_new_content_commit_after_the_update_gives_three_rounds(tmp_path: Path) -> None:
    app, merge, before = _merge_repo(tmp_path)
    (app / "nuovo.txt").write_text("nuovo\n", encoding="utf-8")
    _commit(app, "Contenuto nuovo")
    head = git(app, "rev-parse", "HEAD")
    assert cpr.laps(head, "origin/main", _status({before: "ok", merge: "ok"}), cwd=app) == "3"


def test_two_updates_in_a_row_chain_back_to_the_green_run(tmp_path: Path) -> None:
    app, merge, before = _merge_repo(tmp_path)
    git(app, "checkout", "-q", "main")
    (app / "ancora.txt").write_text("ancora\n", encoding="utf-8")
    _commit(app, "Altra novita su main")
    git(app, "update-ref", "refs/remotes/origin/main", "main")
    git(app, "checkout", "-q", "pr")
    git(app, "merge", "-q", "--no-ff", "-m", "Seconda unione", "main")
    head = git(app, "rev-parse", "HEAD")
    assert cpr.laps(head, "origin/main", _status({before: "ok"}), cwd=app) == "1"  # il primo merge non ha esito
    assert cpr.laps(head, "origin/main", _status({}), cwd=app) == "3"


def test_merging_a_non_main_branch_gives_three_rounds(tmp_path: Path) -> None:
    app, merge, before = _merge_repo(tmp_path)
    git(app, "checkout", "-q", "-b", "altro", before)
    (app / "x.txt").write_text("x\n", encoding="utf-8")
    _commit(app, "Ramo estraneo")
    git(app, "checkout", "-q", "pr")
    git(app, "merge", "-q", "--no-ff", "-m", "Unione di altro", "altro")
    head = git(app, "rev-parse", "HEAD")
    assert cpr.laps(head, "origin/main", _status({merge: "ok", "altro": "ok"}), cwd=app) == "3"


@pytest.mark.parametrize("head", ["", "nonesiste", "--help"])
def test_laps_fails_safe_to_three(tmp_path: Path, head: str) -> None:
    app, _, _ = _merge_repo(tmp_path)
    assert cpr.laps(head, "origin/main", _status({}), cwd=app) == "3"


def test_run_status_from_check_runs() -> None:
    e2e = [n for n in HEAVY if n.startswith("E2E ")]
    ok = [{"name": n, "conclusion": "success"} for n in e2e]
    assert cpr.e2e_status(ok) == "ok"
    assert cpr.e2e_status([{"name": e2e[0].replace("3 giri", FAST), "conclusion": "success"}, *ok[1:]]) == "ok"
    assert cpr.e2e_status(ok[:5]) is None  # una parte manca: non è un «3 giri» completo
    assert cpr.e2e_status([*ok[:5], {"name": e2e[5], "conclusion": "failure"}]) == "ko"
    assert cpr.e2e_status([{"name": n.replace("3 giri", "1 giro"), "conclusion": "success"} for n in e2e]) is None
    assert cpr.e2e_status([]) is None



# --- E2E: Linux 3 giri, Windows 1 giro; Windows non c'è in bozza (decisione del capo, 07/12/2026) ------------------

def _win_one_round(**changed: str) -> list[dict]:
    names = ["Tipo di modifica", "Documenti", *(n.replace("3 giri", "1 giro") if "windows" in n else n for n in HEAVY)]
    return [_check(n, changed.get(n, "SUCCESS")) for n in names]


def test_windows_one_round_with_linux_three_rounds_is_a_valid_gate() -> None:
    assert cpr.verdict(_win_one_round(), docs=False) == "unisci 14/14"


def test_linux_one_round_is_never_a_gate() -> None:
    linux = next(n for n in HEAVY if n.startswith("E2E ubuntu"))
    rollup = [_check(n.replace("3 giri", "1 giro") if n == linux else n) for n in HEAVY]
    why = cpr.verdict(rollup, docs=False)
    assert why.startswith("no ") and "ubuntu-latest (parte 1/3" in why


def test_red_windows_one_round_blocks() -> None:
    win = next(n for n in HEAVY if n.startswith("E2E windows")).replace("3 giri", "1 giro")
    assert not cpr.verdict(_win_one_round(**{win: "FAILURE"}), docs=False).startswith("unisci")


def test_skipped_windows_jobs_of_the_draft_run_do_not_block_the_ready_run() -> None:
    """Bozza solo Linux: i job Windows restano «saltati» (a matrice con il nome non espanso); la corsa pronta li
    rifà verdi con lo stesso nome (job fissi) o li lascia vuoti: nessuno dei due blocca, ma i 14 verdi servono."""
    stale = [_check("Backend, tipi, lint e build (windows-latest)", "SKIPPED", run=5),
             _check("E2E ${{ matrix.os }} (parte ${{ matrix.parte }}/3, 1 giro)", "SKIPPED", run=5)]
    assert cpr.verdict(_win_one_round() + stale, docs=False) == "unisci 14/14"
    assert not cpr.verdict(_win_one_round()[:-1] + stale, docs=False).startswith("unisci")

# --- check-run del commit di testa: un lancio a mano (workflow_dispatch) conta come la corsa della PR ---------------

SHA = "a" * 40
E2E = [n for n in HEAVY if n.startswith("E2E ")]


def _cr(name: str, conclusion: str = "success", sha: str = SHA, app: str = "github-actions", at: str = "2026-12-08T10:00:00Z",
        status: str = "completed", id_: int = 1) -> dict:
    return {"id": id_, "name": name, "status": status, "conclusion": conclusion, "details_url": RUN.format(77),
            "head_sha": sha, "started_at": at, "app": app}


def _pr_one_round() -> list[dict]:
    """Corsa `pull_request` in bozza: tutto verde ma con 1 solo giro."""
    return [_check(n.replace("3 giri", "1 giro"), run=22) if n in E2E else _check(n)
            for n in ["Tipo di modifica", "Documenti", *HEAVY]]


def _merged(check_runs: list[dict] | None, sha: str = SHA) -> str:
    return cpr.verdict(_pr_one_round() + cpr.commit_checks(check_runs, sha), docs=False)


def test_check_run_already_in_the_rollup_is_not_counted_twice() -> None:
    """#261: le stesse corse del rollup tornano dai check-run del commit; contate due volte davano «14 su 24»."""
    rollup = _code()
    again = [dict(_cr(n), details_url=RUN.format(11)) for n in HEAVY]
    assert cpr.commit_checks(again, SHA, rollup) == []
    assert cpr.verdict(rollup + cpr.commit_checks(again, SHA, rollup), docs=False) == "unisci 14/14"


def _esito_cli(tmp_path: Path, fake_source: str, rollup: list[dict] | None = None) -> str:
    fake = tmp_path / "gh.py"
    fake.write_text(fake_source, encoding="utf-8")
    data = {"statusCheckRollup": rollup if rollup is not None else _pr_one_round(), "isDraft": False, "headRefOid": SHA}
    env = {**os.environ, "CONTROLLI_PR_GH": shlex.join([sys.executable, str(fake)])}
    return subprocess.run([sys.executable, "-I", str(SCRIPT), "esito", "codice"], input=json.dumps(data).encode(),
                          capture_output=True, check=True, timeout=60, env=env).stdout.decode().strip()


def test_cli_does_not_count_twice_the_runs_already_in_the_rollup(tmp_path: Path) -> None:
    """Da riga di comando: `gh api` rende le STESSE corse del rollup (stesso nome, stesso run): 14/14, non 14 su 28."""
    again = [dict(_cr(n), details_url=RUN.format(11)) for n in HEAVY]
    source = "import sys\n" + f"sys.stdout.write({json.dumps(json.dumps(again))} + '\\n')\n"
    assert _esito_cli(tmp_path, source, rollup=_code()) == "unisci 14/14"


def test_dispatch_with_three_rounds_on_same_head_satisfies_the_gate() -> None:
    assert cpr.verdict(_pr_one_round(), docs=False).startswith("no ")
    assert _merged([_cr(n) for n in E2E]) == "unisci 14/14"


def test_dispatch_green_on_another_sha_does_not_count() -> None:
    assert _merged([_cr(n, sha="b" * 40) for n in E2E]).startswith("no ")


def test_dispatch_from_another_app_or_still_running_does_not_count() -> None:
    assert _merged([_cr(n, app="altra-app") for n in E2E]).startswith("no ")
    assert _merged([_cr(n, status="in_progress", conclusion="") for n in E2E]).startswith("no ")


def test_newer_red_dispatch_beats_older_green_of_same_name() -> None:
    older = [_cr(n, at="2026-12-08T09:00:00Z", id_=1) for n in E2E]
    assert not _merged(older + [_cr(E2E[0], "failure", at="2026-12-08T11:00:00Z", id_=2)]).startswith("unisci")
    assert _merged(older + [_cr(E2E[0], "failure", at="2026-12-08T08:00:00Z", id_=0)]) == "unisci 14/14"  # più vecchio: non conta


def test_gh_api_failure_falls_back_to_the_rollup_alone(tmp_path: Path) -> None:
    assert _esito_cli(tmp_path, "import sys\nsys.exit(1)\n").startswith("no ")


def test_cli_reads_check_runs_of_the_head_commit_with_paginated_output(tmp_path: Path) -> None:
    pages = [[_cr(n) for n in E2E[:3]], [_cr(n) for n in E2E[3:]]]
    source = "import sys\n" + "".join(f"sys.stdout.write({json.dumps(p)!r} + '\\n')\n" for p in pages)
    assert _esito_cli(tmp_path, source) == "unisci 14/14"

