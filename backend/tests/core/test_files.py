from pathlib import Path

from searchjob.core import files
from searchjob.core.db import engine
from searchjob.core.vault import Vault


def test_encrypted_file_not_plaintext_on_disk(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    v = Vault(engine)
    v.reset()
    v.setup("pw")
    monkeypatch.setattr(files, "vault", v)
    rel = files.save_file("p1/doc.pdf", b"CONTENUTO-IN-CHIARO", encrypted=True)
    assert b"CONTENUTO-IN-CHIARO" not in (tmp_path / rel).read_bytes()
    assert files.read_file(rel) == b"CONTENUTO-IN-CHIARO"


def test_plain_file_roundtrip(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    rel = files.save_file("p1/cv.pdf", b"abc", encrypted=False)
    assert files.read_file(rel) == b"abc"
