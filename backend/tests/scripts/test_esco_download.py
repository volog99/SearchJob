import importlib.util
import zipfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "esco_download.py"
spec = importlib.util.spec_from_file_location("esco_download", SCRIPT)
assert spec and spec.loader
esco_download = importlib.util.module_from_spec(spec)
spec.loader.exec_module(esco_download)


def test_install_extracts_only_italian_csv(tmp_path: Path) -> None:
    archive = tmp_path / "esco.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("ESCO dataset - v1.2.0 - classification - it - csv/occupations_it.csv", "a,b\n")
        z.writestr("ESCO dataset - v1.2.0 - classification - it - csv/skills_it.csv", "c,d\n")
        z.writestr("ESCO dataset - v1.2.0 - classification - it - csv/altro.csv", "x\n")
    dest = tmp_path / "esco"
    written = esco_download.install(str(archive), dest)
    assert sorted(p.name for p in written) == ["occupations_it.csv", "skills_it.csv"]
    assert not (dest / "altro.csv").exists()


def test_install_reports_missing_files(tmp_path: Path) -> None:
    archive = tmp_path / "vuoto.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("occupations_en.csv", "x\n")
    with pytest.raises(SystemExit, match="mancano"):
        esco_download.install(str(archive), tmp_path / "esco")


def test_install_copies_skill_relations_for_related_roles(tmp_path: Path) -> None:
    archive = tmp_path / "esco.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("csv/occupations_it.csv", "a\n")
        z.writestr("csv/skills_it.csv", "b\n")
        z.writestr("csv/occupationSkillRelations_it.csv", "c\n")
    written = esco_download.install(str(archive), tmp_path / "esco")
    assert sorted(p.name for p in written) == ["occupationSkillRelations_it.csv", "occupations_it.csv", "skills_it.csv"]


def test_install_accepts_relations_without_language_suffix(tmp_path: Path) -> None:
    """Gli zip ESCO 1.0 chiamano il file senza lingua (contiene solo URI): si salva con il nome atteso."""
    archive = tmp_path / "esco.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("occupations_it.csv", "a\n")
        z.writestr("skills_it.csv", "b\n")
        z.writestr("occupationSkillRelations.csv", "c\n")
    esco_download.install(str(archive), tmp_path / "esco")
    assert (tmp_path / "esco" / "occupationSkillRelations_it.csv").read_text() == "c\n"
