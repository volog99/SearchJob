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
