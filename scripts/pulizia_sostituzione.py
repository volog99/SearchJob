"""Sostituzione e ripristino della copia personale (spec pulizia §2), usati da `scripts/versione-personale.sh`.

Si spostano solo i file elencati nell'indice della copia (`.versione-personale.json`): `data/`, `.env` e quanto
nasce dall'uso (`.venv`, `node_modules`, interfaccia compilata) restano dove sono. La versione tolta va in
`<cartella>.precedente` (una sola); `ripristina` la scambia con quella in uso. Tutto o niente: se uno spostamento
non riesce, quelli già fatti si annullano. Con SearchJob aperto (porta in `data/porta.txt` che risponde) si aspetta
e non si scrive nulla."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

from pulizia_copia import INDEX, protected

HEALTH = "http://127.0.0.1:{port}/api/v1/utils/health-check/"
POLL = 5


class Refused(Exception):
    """Operazione rifiutata: il messaggio è per l'utente, nessun file è cambiato."""


class AppOpen(Refused):
    pass


def app_running(dest: Path) -> bool:
    try:
        port = int((dest / "data" / "porta.txt").read_text(encoding="utf-8").strip())
        with urllib.request.urlopen(HEALTH.format(port=port), timeout=2) as resp:  # noqa: S310 - solo 127.0.0.1
            return bool(resp.status == 200)
    except (OSError, ValueError):
        return False


def wait_closed(dest: Path, seconds: float, sleep: Callable[[float], None] = time.sleep) -> None:
    deadline, told = time.monotonic() + seconds, False
    while app_running(dest):
        if time.monotonic() >= deadline:
            raise AppOpen("SearchJob è aperto: chiudilo con «Ferma SearchJob.bat» e riprova. Nessun file è cambiato.")
        if not told:
            print(f"SearchJob è aperto: aspetto che si chiuda (al massimo {int(seconds // 60)} minuti)...", flush=True)
            told = True
        sleep(POLL)


def _index(folder: Path) -> dict[str, object] | None:
    try:
        data = json.loads((folder / INDEX).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("file"), list) else None


def _files(index: dict[str, object]) -> list[str]:
    files = [str(f) for f in index["file"]]  # type: ignore[union-attr]
    bad = [f for f in files if protected(f) or f.startswith("/") or ".." in f.split("/")]
    if bad:
        raise Refused(f"L'elenco della copia comprende file che non le appartengono ({bad[0]}): data/ e .env "
                      "non si toccano. Nessun file è cambiato.")
    return [*files, INDEX]


def _check_dest(dest: Path) -> dict[str, object] | None:
    if (dest / ".git").exists():
        raise Refused(f"{dest} è un repository git (la cartella di sviluppo): non la sostituisco.")
    index = _index(dest)
    if index is None and dest.exists():
        extra = sorted(e.name for e in dest.iterdir() if e.name not in ("data", ".env"))
        if extra:
            raise Refused(f"{dest} non è una copia generata da versione-personale.sh (contiene {', '.join(extra[:3])}): "
                          "non la tocco.")
    return index


def _move(src: Path, dst: Path, rels: list[str], journal: list[tuple[Path, Path]]) -> None:
    for rel in rels:
        source = src / rel
        if not source.is_file():
            continue
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(source, target)
        journal.append((source, target))


def _undo(journal: list[tuple[Path, Path]]) -> None:
    for source, target in reversed(journal):
        os.replace(target, source)


def _prune(root: Path, rels: list[str]) -> None:
    dirs = {p for rel in rels for p in (root / rel).parents if root in p.parents}
    for folder in sorted(dirs, key=lambda p: len(p.parts), reverse=True):
        if folder.is_dir() and not any(folder.iterdir()) and not protected(folder.relative_to(root).as_posix()):
            folder.rmdir()


def _safe_rmtree(folder: Path) -> None:
    if not folder.exists():
        return
    if any((folder / name).exists() for name in ("data", ".env", ".git")):
        raise Refused(f"{folder} contiene dati o un repository: non la cancello.")
    shutil.rmtree(folder)


def _swap(incoming: Path, incoming_files: list[str], dest: Path, current: list[str] | None) -> None:
    """La versione in `incoming` entra in `dest`; quella in uso va in `<dest>.precedente`."""
    prev, staging = dest.with_name(dest.name + ".precedente"), dest.with_name(dest.name + ".precedente-nuova")
    _safe_rmtree(staging)
    journal: list[tuple[Path, Path]] = []
    try:
        if current is not None:
            _move(dest, staging, current, journal)
        dest.mkdir(parents=True, exist_ok=True)
        _move(incoming, dest, incoming_files, journal)
    except OSError as exc:
        _undo(journal)
        raise Refused(f"Sostituzione non riuscita ({exc.strerror or exc}): rimessa la versione di prima.") from None
    if current is not None:
        _prune(dest, current)
        _safe_rmtree(prev)
        staging.rename(prev)


def replace(new: Path, dest: Path, wait_seconds: float = 1800) -> None:
    incoming = _index(new)
    if incoming is None:
        raise Refused(f"{new} non contiene una copia preparata.")
    index = _check_dest(dest)
    files, current = _files(incoming), _files(index) if index else None
    wait_closed(dest, wait_seconds)
    _swap(new, files, dest, current)


def restore(dest: Path, wait_seconds: float = 1800) -> None:
    prev = dest.with_name(dest.name + ".precedente")
    index, old = _check_dest(dest), _index(prev)
    if index is None or old is None:
        raise Refused("Non c'è una versione precedente da rimettere.")
    current, files = _files(index), _files(old)
    wait_closed(dest, wait_seconds)
    held = dest.with_name(dest.name + ".ripristino")
    _safe_rmtree(held)
    prev.rename(held)  # così _swap può ricreare `.precedente` con la versione tolta
    try:
        _swap(held, files, dest, current)
    except Refused:
        held.rename(prev)
        raise
    _safe_rmtree(held)


def _run_replace(args: argparse.Namespace) -> int:
    replace(args.nuova, args.destinazione, args.attesa)
    print(f"Versione personale aggiornata in {args.destinazione}. Quella di prima è in "
          f"{args.destinazione.name}.precedente: per rimetterla, versione-personale.sh --ripristina.")
    return 0


def _run_restore(args: argparse.Namespace) -> int:
    restore(args.destinazione, args.attesa)
    print(f"Rimessa la versione precedente in {args.destinazione}; quella tolta è in {args.destinazione.name}.precedente.")
    return 0


def _guarded(run: Callable[[argparse.Namespace], int]) -> Callable[[argparse.Namespace], int]:
    def call(args: argparse.Namespace) -> int:
        try:
            return run(args)
        except AppOpen as exc:
            print(exc)
            return 3
        except Refused as exc:
            print(exc)
            return 2

    return call


def add_commands(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    rep = sub.add_parser("sostituisci")
    rep.add_argument("--nuova", type=Path, required=True)
    rep.add_argument("--destinazione", type=Path, required=True)
    rep.add_argument("--attesa", type=float, default=1800)
    rep.set_defaults(run=_guarded(_run_replace))
    res = sub.add_parser("ripristina")
    res.add_argument("--destinazione", type=Path, required=True)
    res.add_argument("--attesa", type=float, default=1800)
    res.set_defaults(run=_guarded(_run_restore))
