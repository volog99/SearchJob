"""Configurazione automatica dell'avvio per Windows (scripts/setup_env.py): solo file temporanei."""

import importlib.util
import socket
import sqlite3
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("setup_env", Path(__file__).parents[3] / "scripts" / "setup_env.py")
setup_env = importlib.util.module_from_spec(SPEC)  # type: ignore[arg-type]
SPEC.loader.exec_module(setup_env)  # type: ignore[union-attr]

EXAMPLE = """# esempio
FASTAPI_ENV=development
PROJECT_NAME=SearchJob
SECRET_KEY=changethis
FIRST_SUPERUSER=admin@example.com
FIRST_SUPERUSER_PASSWORD=changethis
DATABASE_URL=sqlite:///../data/searchjob.db
"""


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / ".env.example").write_text(EXAMPLE, encoding="utf-8")
    (tmp_path / "frontend" / "src").mkdir(parents=True)
    (tmp_path / "frontend" / "src" / "main.tsx").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "frontend" / "package.json").write_text("{}", encoding="utf-8")
    (tmp_path / "data").mkdir()
    return tmp_path


def _env(root: Path) -> dict[str, str]:
    lines = (root / ".env").read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))


def test_env_created_with_random_secrets(root: Path) -> None:
    password = setup_env.ensure_env(root)
    env = _env(root)
    assert password and env["FIRST_SUPERUSER_PASSWORD"] == password and len(password) >= 16
    assert env["SECRET_KEY"] != "changethis" and len(env["SECRET_KEY"]) >= 40
    assert "FASTAPI_ENV" not in env and env["ACCESSO_RETE"] == "false"
    first = (root / "data" / "primo-accesso.txt").read_text(encoding="utf-8")
    assert password in first and env["FIRST_SUPERUSER"] in first


def test_existing_env_never_overwritten(root: Path) -> None:
    (root / ".env").write_text("SECRET_KEY=mia\n", encoding="utf-8")
    assert setup_env.ensure_env(root) is None
    assert (root / ".env").read_text(encoding="utf-8") == "SECRET_KEY=mia\n"


def test_two_installs_get_different_secrets(root: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    other = tmp_path_factory.mktemp("altro")
    (other / ".env.example").write_text(EXAMPLE, encoding="utf-8")
    (other / "data").mkdir()
    setup_env.ensure_env(root)
    setup_env.ensure_env(other)
    assert _env(root)["SECRET_KEY"] != _env(other)["SECRET_KEY"]


def test_env_created_even_without_example(tmp_path: Path) -> None:
    """Senza .env.example (cartella scaricata a metà) il primo avvio non deve fermarsi."""
    password = setup_env.ensure_env(tmp_path)
    env = _env(tmp_path)
    assert password and env["FIRST_SUPERUSER_PASSWORD"] == password
    assert len(env["SECRET_KEY"]) >= 40 and env["FIRST_SUPERUSER"] == setup_env.ADMIN


def test_project_ships_env_example() -> None:
    """Il .env.example del progetto esiste (non escluso dai file ignorati) e ha le chiavi obbligatorie."""
    text = (Path(__file__).parents[3] / ".env.example").read_text(encoding="utf-8")
    for key in ("SECRET_KEY=", "FIRST_SUPERUSER=", "FIRST_SUPERUSER_PASSWORD="):
        assert key in text


def _built(root: Path) -> None:
    out = root / "backend" / "searchjob" / "frontend"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text("<html></html>", encoding="utf-8")


def test_frontend_rebuilt_when_output_missing(root: Path) -> None:
    _built(root)
    setup_env.mark_frontend_built(root)
    (root / "backend" / "searchjob" / "frontend" / "index.html").unlink()  # cancellata (vecchio avvia.ps1)
    assert setup_env.frontend_stale(root) is True


def test_frontend_rebuilt_only_when_changed(root: Path) -> None:
    assert setup_env.frontend_stale(root) is True
    _built(root)
    setup_env.mark_frontend_built(root)
    assert setup_env.frontend_stale(root) is False
    (root / "frontend" / "src" / "main.tsx").write_text("console.log(2)", encoding="utf-8")
    assert setup_env.frontend_stale(root) is True


def _schema(root: Path, version: str) -> None:
    """Database finto con la sola tabella di alembic alla versione indicata."""
    db = root / "data" / "searchjob.db"
    db.unlink(missing_ok=True)
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        conn.execute("INSERT INTO alembic_version VALUES (?)", (version,))
    conn.close()


def test_backup_keeps_last_five(root: Path) -> None:
    _schema(root, "0040")
    (root / "data" / "documenti").mkdir()
    (root / "data" / "documenti" / "cv.enc").write_bytes(b"x")
    for i in range(7):
        setup_env.backup_data(root, stamp=f"2026-11-0{i + 1}_10-00")
    kept = sorted(p.name for p in (root / "data" / "backup").iterdir())
    assert kept == [f"2026-11-0{i}_10-00" for i in range(3, 8)]
    last = root / "data" / "backup" / "2026-11-07_10-00"
    db = (root / "data" / "searchjob.db").read_bytes()
    assert (last / "searchjob.db").read_bytes() == db and (last / "documenti" / "cv.enc").exists()
    assert not (last / "backup").exists()  # i backup non finiscono dentro i backup


def test_backup_skips_collaudo_registry(root: Path) -> None:
    """Il registro del collaudo (spec finestra-collaudo) si scrive mentre l'altro server copia: resta fuori."""
    _schema(root, "0040")
    (root / "data" / "collaudo" / "giri").mkdir(parents=True)
    (root / "data" / "collaudo" / ".lock").write_bytes(b"")
    target = setup_env.backup_data(root, stamp="2026-12-05_10-00")
    assert (target / "searchjob.db").exists() and not (target / "collaudo").exists()


def test_backup_before_migration_never_rotated_away(root: Path) -> None:
    _schema(root, "0040")
    setup_env.backup_data(root, stamp="2026-11-01_10-00")
    setup_env.backup_data(root, stamp="2026-11-02_10-00")  # avvio con l'aggiornamento: poi la migrazione
    _schema(root, "0041")
    for day in range(3, 10):
        setup_env.backup_data(root, stamp=f"2026-11-0{day}_10-00")
    kept = sorted(p.name for p in (root / "data" / "backup").iterdir())
    assert kept == ["2026-11-02_10-00"] + [f"2026-11-0{day}_10-00" for day in range(5, 10)]


def test_backup_keeps_one_per_schema_for_last_versions(root: Path) -> None:
    for n in range(4):
        _schema(root, f"00{40 + n}")
        setup_env.backup_data(root, stamp=f"2026-11-0{n + 1}_10-00", keep=1, keep_schemas=2)
    kept = sorted(p.name for p in (root / "data" / "backup").iterdir())
    assert kept == ["2026-11-02_10-00", "2026-11-03_10-00", "2026-11-04_10-00"]


OTHER_FOLDERS = ("2026-10-30_09-00-00_prima-del-ripristino", "2026-10-31_09-00-00_pulizia",
                 "2026-10-31_10-00-00_manutenzione")


def test_broken_database_never_rotates_good_backups_away(root: Path) -> None:
    """Errore 450: con il database rotto ogni avvio fa una copia rotta; la rotazione non deve far sparire il backup
    buono né le cartelle della manutenzione (pulizia, copia prima del ripristino)."""
    _schema(root, "0040")
    setup_env.backup_data(root, stamp="2026-11-01_10-00")
    backup = root / "data" / "backup"
    for name in OTHER_FOLDERS:
        (backup / name).mkdir()
        (backup / name / "x").write_bytes(b"x")
    (root / "data" / "searchjob.db").write_bytes(b"rotto")
    for day in range(2, 8):
        setup_env.backup_data(root, stamp=f"2026-11-0{day}_10-00")
    kept = {p.name for p in backup.iterdir()}
    assert "2026-11-01_10-00" in kept and set(OTHER_FOLDERS) <= kept
    assert (backup / "2026-11-01_10-00" / "searchjob.db").read_bytes() != b"rotto"


def test_rotation_counts_only_startup_backups(root: Path) -> None:
    _schema(root, "0040")
    (root / "data" / "backup").mkdir()
    for name in OTHER_FOLDERS:
        (root / "data" / "backup" / name).mkdir()
    for day in range(1, 8):
        setup_env.backup_data(root, stamp=f"2026-11-0{day}_10-00")
    kept = sorted(p.name for p in (root / "data" / "backup").iterdir())
    assert kept == sorted(OTHER_FOLDERS) + [f"2026-11-0{day}_10-00" for day in range(3, 8)]


def test_latest_good_copy_kept_even_with_clock_moved_back(root: Path) -> None:
    """La copia appena fatta è il backup buono più recente: resta anche se il nome (orologio indietro) è il più
    vecchio."""
    _schema(root, "0040")
    for day in range(3, 8):
        setup_env.backup_data(root, stamp=f"2026-11-0{day}_10-00")
    setup_env.backup_data(root, stamp="2026-11-01_10-00")
    assert (root / "data" / "backup" / "2026-11-01_10-00").is_dir()


def test_startup_name_matches_maintenance() -> None:
    """Contratto: la manutenzione riconosce come backup dell'avvio le stesse cartelle che setup_env.py ruota."""
    from searchjob.maintenance import service

    assert setup_env.STARTUP_NAME.pattern == service.STARTUP_NAME.pattern


def test_env_command_never_prints_password(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert setup_env.main(["setup_env.py", "env"], root=root) == 0
    out = capsys.readouterr().out
    password = _env(root)["FIRST_SUPERUSER_PASSWORD"]
    assert password not in out  # finirebbe nel registro di avvio (avvio.log)
    assert "admin@example.com" in out and "primo-accesso.txt" in out
    assert password in (root / "data" / "primo-accesso.txt").read_text(encoding="utf-8")
    assert setup_env.main(["setup_env.py", "env"], root=root) == 0
    assert capsys.readouterr().out == ""  # .env già presente: niente da dire


def test_preflight_warnings(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    deep = root / "OneDrive - Personale" / ("x" * 230)
    problems = setup_env.preflight(deep, free_bytes=1 * 1024**3)
    kinds = {p["tipo"] for p in problems}
    assert kinds == {"onedrive", "percorso_lungo", "spazio"}
    assert all(p["messaggio"] for p in problems)
    assert setup_env.preflight(root, free_bytes=50 * 1024**3) == []


def test_free_port_skips_busy_one() -> None:
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        assert setup_env.free_port(port) != port


def test_host_follows_network_setting(root: Path) -> None:
    setup_env.ensure_env(root)
    assert setup_env.host(root) == "127.0.0.1"
    (root / ".env").write_text((root / ".env").read_text(encoding="utf-8").replace("ACCESSO_RETE=false",
                                                                                  "ACCESSO_RETE=true"), encoding="utf-8")
    assert setup_env.host(root) == "0.0.0.0"


# --- Avvio senza errori nascosti (piano di stabilizzazione, S2) ---


def test_frontend_stale_exit_codes_distinguish_up_to_date_from_crash(root: Path) -> None:
    """«Aggiornata» ha un codice suo (10): un crash di Python (1) porta a ricompilare, mai a saltare."""
    assert setup_env.main(["setup_env.py", "frontend-stale"], root=root) == 0
    _built(root)
    setup_env.mark_frontend_built(root)
    assert setup_env.main(["setup_env.py", "frontend-stale"], root=root) == setup_env.UP_TO_DATE == 10


def test_failed_build_leaves_signal_until_next_good_build(root: Path) -> None:
    signal = root / "data" / setup_env.STALE_SIGNAL
    assert setup_env.main(["setup_env.py", "frontend-failed"], root=root) == 0
    assert signal.is_file()
    _built(root)
    assert setup_env.main(["setup_env.py", "frontend-done"], root=root) == 0
    assert not signal.exists()


def test_backup_failure_is_reported(root: Path, monkeypatch: pytest.MonkeyPatch,
                                    capsys: pytest.CaptureFixture[str]) -> None:
    def broken(_root: Path) -> None:
        raise OSError("disco pieno")

    monkeypatch.setattr(setup_env, "backup_data", broken)
    assert setup_env.main(["setup_env.py", "backup"], root=root) == 1
    assert "Backup dei dati non riuscito" in capsys.readouterr().out


def test_env_failure_is_reported(root: Path, monkeypatch: pytest.MonkeyPatch,
                                 capsys: pytest.CaptureFixture[str]) -> None:
    def broken(_root: Path) -> bool:
        raise PermissionError("sola lettura")

    monkeypatch.setattr(setup_env, "ensure_env", broken)
    assert setup_env.main(["setup_env.py", "env"], root=root) == 1
    assert "Configurazione non riuscita" in capsys.readouterr().out


def test_signal_name_matches_backend() -> None:
    """Contratto fra lo script di avvio (solo libreria standard) e il backend che mostra l'avviso."""
    from searchjob.core import startup

    assert setup_env.STALE_SIGNAL == startup.STALE_SIGNAL


def test_launcher_checks_every_step() -> None:
    """avvia.ps1: ogni passo che può fallire controlla l'esito (errore 290, inventario 4 e 5)."""
    ps1 = (Path(__file__).parents[3] / "scripts" / "windows" / "avvia.ps1").read_text(encoding="utf-8")
    lines = [line.strip() for line in ps1.splitlines()]
    for step in ("Py env", "Py backup", "Py frontend-stale"):
        i = next(n for n, line in enumerate(lines) if line.split("#")[0].strip() == step)
        assert "$LASTEXITCODE" in lines[i + 1], f"{step}: esito non controllato"
    assert "Py frontend-stale" in ps1 and "-eq 10" in ps1
    assert "Py frontend-failed" in ps1
