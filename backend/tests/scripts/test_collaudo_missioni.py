"""`scripts/collaudo_missioni.py` e `docs/collaudo/missioni.json`: contratto delle missioni. Solo dati finti."""

import importlib.util
import json
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "collaudo_missioni.py"
GUIDE = ROOT / "docs" / "prove" / "collaudo-capo.md"
MISSIONS = ROOT / "docs" / "collaudo" / "missioni.json"
VOCI = ROOT / "docs" / "collaudo" / "voci.json"

MISSION_TYPES = {"id": str, "titolo": str, "obiettivo": str, "descrizione": str, "chi": list, "atteso": str,
                 "non_si_annulla": str, "chiama_carlo": str, "passi": list}
STEP_TYPES = {"voce": str, "fare": str, "atteso": str, "monitor": str, "non_si_annulla": str, "rischio": bool,
              "fermati": str, "chi": str}


def _module() -> Any:
    spec = importlib.util.spec_from_file_location("collaudo_missioni", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _committed() -> list[dict[str, Any]]:
    data = json.loads(MISSIONS.read_bytes().decode("utf-8"))
    assert isinstance(data, list)
    return data


def _step(voce: str, *extra: str, risk: str = "Niente.") -> str:
    lines = [f"### Passo 1 — {voce}", "- **Cosa fare:** Premi.", "- **Cosa deve succedere:** Succede.",
             "- **Monitor:** Niente.", f"- **Non si annulla:** {risk}", "- **Fermati e chiama Carlo:** Mai.", *extra]
    return "\n".join(lines) + "\n"


def _mission(id_: str | None = "M01", *steps: str, who: str = "capo", voices: str | None = None) -> str:
    steps = steps or (_step("AAA-01"),)
    if voices is None:
        voices = ", ".join(re.findall(r"### Passo \d+ — (\S+)", "".join(steps)))
    head = ["## Missione 1 — Finta", *([f"**Id:** {id_}"] if id_ is not None else []),
            "**Obiettivo:** Provare.", f"**Chi la fa:** {who}", "**Descrizione:** Con **grassetto** e `codice`.",
            f"**Voci:** {voices}", "**Risposta attesa finale:** Fatto.", "**Cosa non si annulla:** Niente.",
            "**Quando chiamare Carlo:** Mai."]
    return "\n\n".join(head) + "\n\n" + "\n".join(steps)


def _guide(*missions: str, retired: str = "") -> str:
    return f"# Guida finta\n\n**Id ritirati:** {retired}\n\n## Prima\n\nTesto libero.\n\n" + "\n".join(missions)


def _line_of(text: str, needle: str, last: bool = True) -> int:
    found = [n for n, line in enumerate(text.splitlines(), 1) if needle in line]
    return found[-1 if last else 0]


def _fails(text: str, needle: str, reason: str) -> None:
    module = _module()
    with pytest.raises(module.GuideError) as caught:
        module.parse(text)
    assert str(caught.value).startswith(f"riga {_line_of(text, needle)}:")
    assert reason in str(caught.value)


def test_committed_json_is_the_generated_one() -> None:
    module = _module()
    generated = module.render(module.parse(GUIDE.read_bytes().decode("utf-8"))).encode("utf-8")
    assert MISSIONS.read_bytes() == generated


def test_real_guide_missions_and_steps() -> None:
    missions = _committed()
    assert [m["id"] for m in missions] == [f"M{n:02d}" for n in range(1, 9)]
    assert sum(len(m["passi"]) for m in missions) == 51
    guide = GUIDE.read_bytes().decode("utf-8")
    assert re.search(r"^\*\*Id ritirati:\*\*", guide, re.MULTILINE)
    assert "segna ogni passo una volta, dopo i tre datori; difetto se uno fallisce, con il datore nella nota" in (
        missions[5]["descrizione"])
    assert "Per chiudere:" in missions[7]["descrizione"]


def test_every_voice_exists_and_is_not_removed() -> None:
    voci = {v["id"]: v for v in json.loads(VOCI.read_bytes().decode("utf-8"))}
    for mission in _committed():
        for step in mission["passi"]:
            assert step["voce"] in voci, step["voce"]
            assert not voci[step["voce"]]["tolta"], step["voce"]


def test_closed_schema() -> None:
    for mission in _committed():
        assert {k: type(v) for k, v in mission.items()} == MISSION_TYPES
        assert re.fullmatch(r"M\d{2,3}", mission["id"])
        assert set(mission["chi"]) <= {"capo", "carlo"}
        for step in mission["passi"]:
            assert {k: type(v) for k, v in step.items()} == STEP_TYPES
            assert step["chi"] in {"capo", "carlo"}


def test_no_email_nor_long_number() -> None:
    text = MISSIONS.read_bytes().decode("utf-8")
    assert not re.findall(r"[\w.+-]+@[\w-]+\.\w+", text)
    assert not re.findall(r"\d(?:[ ./-]?\d){5,}", text)


def test_no_risky_step_for_carlo_and_voices_unique_per_mission() -> None:
    for mission in _committed():
        assert not [s for s in mission["passi"] if s["rischio"] and s["chi"] == "carlo"], mission["id"]
        voices = [s["voce"] for s in mission["passi"]]
        assert len(voices) == len(set(voices)), mission["id"]


def test_parse_fields_and_defaults() -> None:
    module = _module()
    text = _guide(_mission("M07", _step("AAA-01", risk="**L'email** parte."), _step("AAA-02"),
                           _step("AAA-03", "- **Chi:** carlo", risk="**Niente**."), who="capo e Carlo"))
    [mission] = module.parse(text.replace("\n", "\r\n"))
    assert mission["chi"] == ["capo", "carlo"]
    assert mission["descrizione"] == "Con **grassetto** e `codice`."
    assert [s["rischio"] for s in mission["passi"]] == [True, False, False]
    assert [s["chi"] for s in mission["passi"]] == ["capo", "capo", "carlo"]


def test_empty_fields_do_not_break() -> None:
    module = _module()
    [mission] = module.parse("## Missione 1 — Vuota\n**Id:** M01\n")
    assert mission == {"id": "M01", "titolo": "Vuota", "obiettivo": "", "descrizione": "", "chi": [], "atteso": "",
                       "non_si_annulla": "", "chiama_carlo": "", "passi": []}
    assert module.parse("") == []
    assert module.render([]) == "[]\n"


def test_reordering_keeps_ids() -> None:
    module = _module()
    first, second = _mission("M01"), _mission("M02", _step("BBB-01"))
    straight = {m["id"]: m for m in module.parse(_guide(first, second))}
    swapped = module.parse(_guide(second, first))
    assert [m["id"] for m in swapped] == ["M02", "M01"]
    assert {m["id"]: m for m in swapped} == straight


def test_second_retired_line_stops() -> None:
    text = _guide(_mission("M01"), retired="M01").replace("## Prima", "**Id ritirati:** M09\n\n## Prima")
    _fails(text, "**Id ritirati:** M09", "seconda riga")


@pytest.mark.parametrize(("second", "retired", "needle", "reason"), [
    (_mission("M01"), "", "**Id:** M01", "doppio"),
    (_mission("M02"), "M02, M09", "**Id:** M02", "ritirato"),
    (_mission("X2"), "", "**Id:** X2", "non valido"),
    (_mission(None), "", "## Missione", "senza **Id:**"),
])
def test_bad_ids_stop_with_line(second: str, retired: str, needle: str, reason: str) -> None:
    _fails(_guide(_mission("M01"), second, retired=retired), needle, reason)


@pytest.mark.parametrize(("who", "risk", "reason"), [
    ("capo e Carlo", "La spesa.", "rischio"),
    ("capo", "Niente.", "non è in «Chi la fa»"),
    ("", "Niente.", "non è in «Chi la fa»"),
])
def test_carlo_step_not_allowed(who: str, risk: str, reason: str) -> None:
    _fails(_guide(_mission("M01", _step("AAA-01", "- **Chi:** carlo", risk=risk), who=who)), "**Chi:** carlo", reason)


@pytest.mark.parametrize(("mission", "needle", "reason"), [
    (_mission(voices="AAA-01, AAA-02"), "**Voci:**", "diversa dai passi"),
    (_mission("M01", _step("AAA-01"), _step("AAA-01"), voices="AAA-01"), "### Passo", "due volte"),
    (_mission() + "\nUn paragrafo sciolto.\n", "sciolto", "non riconosciuto"),
    (_mission() + "- **Altro:** x\n", "**Altro:**", "non riconosciuto"),
    (_mission() + "**Descrizione:** dopo i passi.\n", "dopo i passi", "non riconosciuto"),
    (_mission() + "- **Monitor:** ancora.\n", "ancora", "ripetuto"),
    (_mission() + "\n## Altro capitolo\n", "Altro capitolo", "non riconosciuto"),
    (_mission(who="nessuno"), "**Chi la fa:**", "nessuno"),
    (_mission("M01", _step("AAA-01", "- **Chi:** tutti")), "**Chi:** tutti", "tutti"),
])
def test_unknown_or_inconsistent_text_stops_with_line(mission: str, needle: str, reason: str) -> None:
    _fails(_guide(mission), needle, reason)


def test_mistyped_first_heading_is_not_skipped() -> None:
    _fails(_guide(_mission().replace("## Missione 1", "## Missone 1")).split("### Passo")[0], "**Id:** M01",
           "fuori da una missione")


def test_main_writes_and_reports(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    module = _module()
    source, target = tmp_path / "guida.md", tmp_path / "missioni.json"
    source.write_text(_guide(_mission()), encoding="utf-8")
    assert module.main(["--da", str(source), "--a", str(target)]) == 0
    assert b"\r" not in target.read_bytes()
    assert json.loads(target.read_text(encoding="utf-8"))[0]["id"] == "M01"
    source.write_text(_guide(_mission(None)), encoding="utf-8")
    before = target.read_bytes()
    assert module.main(["--da", str(source), "--a", str(target)]) == 1
    assert "riga " in capsys.readouterr().err
    assert target.read_bytes() == before
