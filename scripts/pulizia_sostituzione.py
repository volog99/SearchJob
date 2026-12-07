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
from pathlib import Path, PurePosixPath, PureWindowsPath

from pulizia_copia import INDEX, protected, say

HEALTH = "http://127.0.0.1:{port}/api/v1/utils/health-check/"
JOURNAL = ".scambio-in-corso.json"  # in `.precedente-nuova` durante uno scambio: origine e file in arrivo
POLL = 5


class Refused(Exception):
    """Operazione rifiutata: il messaggio è per l'utente, nessun file è cambiato."""


class AppOpen(Refused):
    pass


class Incomplete(Exception):
    """La versione nuova è in uso, ma quella di prima non è stata salvata in `.precedente` (codice 4)."""


class Broken(Exception):
    """Scambio a metà che non si è potuto annullare (codice 5): il messaggio dice dove sono i file."""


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
            say(f"SearchJob è aperto: aspetto che si chiuda (al massimo {int(seconds // 60)} minuti)...")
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
    bad = [f for f in files if protected(f) or "\\" in f or ":" in f or PurePosixPath(f).is_absolute()
           or PureWindowsPath(f).is_absolute()
           or any(p in ("", ".", "..") or p != p.rstrip(". ") for p in f.split("/"))]  # una voce, un solo file
    if bad:
        raise Refused(f"L'elenco della copia comprende file che non le appartengono ({bad[0]}): data/ e .env "
                      "non si toccano. Nessun file è cambiato.")
    return [*files, INDEX]


def _refuse_git(dest: Path) -> None:
    if (dest / ".git").exists():
        raise Refused(f"{dest} è un repository git (la cartella di sviluppo): non la sostituisco.")


def _check_dest(dest: Path) -> dict[str, object] | None:
    _refuse_git(dest)
    index = _index(dest)
    if index is None and dest.exists():
        extra = sorted(e.name for e in dest.iterdir() if e.name.lower() not in ("data", ".env"))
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


def _remove_empty(folder: Path) -> None:
    """Toglie solo cartelle vuote: un file rimasto non si cancella mai."""
    if not folder.is_dir():
        return
    for sub in sorted((p for p in folder.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        if not any(sub.iterdir()):
            sub.rmdir()
    if not any(folder.iterdir()):
        folder.rmdir()


def _sibling(dest: Path, suffix: str) -> Path:
    return dest.with_name(dest.name + suffix)


def recover(dest: Path) -> None:
    """Rimette a posto le cartelle lasciate da un giro interrotto (corrente staccata, PC spento): mai cancellate.
    `.precedente-nuova` e `dest` entrambe con l'indice = scambio finito, manca solo il nome: diventa `.precedente`.
    Altrimenti lo scambio era a metà: i suoi file tornano in `dest` (quelli presi da `.ripristino` tornano lì)."""
    prev, staging, held = (_sibling(dest, s) for s in (".precedente", ".precedente-nuova", ".ripristino"))
    for folder in (staging, held):
        if any((folder / name).exists() for name in ("data", ".env", ".git")):
            raise Refused(f"{folder} contiene dati o un repository: non la tocco.")
    try:
        if staging.exists() and _index(staging) is not None and _index(dest) is not None:
            (staging / JOURNAL).unlink(missing_ok=True)
            _safe_rmtree(prev)
            staging.rename(prev)
            say(f"Un aggiornamento interrotto non aveva salvato la versione di prima: ora è in {prev.name}.")
        elif staging.exists():
            # i file già entrati in `dest` (non più nella cartella d'origine) tornano da dove venivano, anche quelli
            # senza un corrispondente nella versione vecchia (per esempio una migrazione nuova)
            # Solo se la seconda fase era cominciata: indice vecchio già in `.precedente-nuova` (la prima fase lo sposta
            # per ultimo) o nessuna versione da salvare. Prima, i file in `dest` sono tutti della versione in uso,
            # anche se l'origine non c'è più (cancellata dal trap dello script).
            journal = _journal(staging)
            # Prima generazione: l'indice entra per ultimo; se è già in `dest` la fase 2 era finita (manca il registro).
            if journal is not None and ((journal[2] and not (dest / INDEX).exists()) or (staging / INDEX).exists()):
                origin, incoming, _ = journal
                for rel in incoming:
                    if (dest / rel).is_file() and not (origin / rel).exists():
                        (origin / rel).parent.mkdir(parents=True, exist_ok=True)
                        os.replace(dest / rel, origin / rel)
            (staging / JOURNAL).unlink(missing_ok=True)
            for source in sorted(p for p in staging.rglob("*") if p.is_file()):
                rel = source.relative_to(staging)
                target = dest / rel
                if target.is_file() and held.is_dir():  # viene dalla versione precedente: torna lì
                    (held / rel).parent.mkdir(parents=True, exist_ok=True)
                    os.replace(target, held / rel)
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(source, target)
            _remove_empty(staging)
            say(f"Un aggiornamento interrotto aveva lasciato a metà {dest.name}: rimessa la versione che era in uso.")
        _remove_empty(held)  # un ripristino finito ma senza pulizia lascia solo cartelle vuote
        if held.exists():
            if prev.exists():
                raise Refused(f"Ci sono sia {prev.name} sia {held.name}: controllale a mano, non le cancello.")
            held.rename(prev)
    except OSError:
        raise Broken(f"Non riesco a rimettere a posto un aggiornamento interrotto: i file della versione di prima "
                     f"sono in {staging.name}. Non cancellare quella cartella; chiudi i programmi che usano "
                     "SearchJob e rilancia.") from None


def _journal(staging: Path) -> tuple[Path, list[str], bool] | None:
    """(cartella d'origine, file in arrivo, prima generazione) scritti da _swap prima di spostare; None se manca o
    non è valido."""
    try:
        data = json.loads((staging / JOURNAL).read_text(encoding="utf-8"))
        origin, files = Path(str(data["origine"])), [str(f) for f in data["file"]]
        first = data["prima_generazione"] is True
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return origin, _files({"file": [f for f in files if f != INDEX]}), first


def _safe_rmtree(folder: Path) -> None:
    if not folder.exists():
        return
    if any((folder / name).exists() for name in ("data", ".env", ".git")):
        raise Refused(f"{folder} contiene dati o un repository: non la cancello.")
    shutil.rmtree(folder)


def _swap(incoming: Path, incoming_files: list[str], dest: Path, current: list[str] | None) -> None:
    """La versione in `incoming` entra in `dest`; quella in uso va in `<dest>.precedente`."""
    prev, staging = _sibling(dest, ".precedente"), _sibling(dest, ".precedente-nuova")
    if staging.exists():  # recover() la sistema prima: qui non si cancella mai
        raise Refused(f"{staging} esiste ancora: rilancia, la rimetto a posto prima di sostituire.")
    journal: list[tuple[Path, Path]] = []
    try:
        # prima di spostare: da dove vengono i file in arrivo, per recover() se il giro si interrompe
        staging.mkdir(parents=True)
        (staging / JOURNAL).write_text(json.dumps({"origine": str(incoming), "file": incoming_files,
                                                   "prima_generazione": current is None}), encoding="utf-8")
        if current is not None:
            _move(dest, staging, current, journal)
        dest.mkdir(parents=True, exist_ok=True)
        _move(incoming, dest, incoming_files, journal)
    except BaseException as exc:  # anche Ctrl+C o la finestra chiusa: si annulla prima di uscire
        try:
            _undo(journal)
            (staging / JOURNAL).unlink(missing_ok=True)
            _remove_empty(staging)
        except OSError:
            raise Broken(f"Sostituzione interrotta a metà e non annullata: i file della versione di prima sono in "
                         f"{staging.name}. Non cancellare quella cartella: chiudi i programmi che usano SearchJob e "
                         "rilancia lo script, che li rimette a posto.") from None
        if not isinstance(exc, (OSError, KeyboardInterrupt)):
            raise
        reason = "un file è in uso o non si può spostare" if isinstance(exc, OSError) else "interrotta"
        raise Refused(f"Sostituzione non riuscita ({reason}): rimessa la versione di prima.") from None
    try:
        (staging / JOURNAL).unlink(missing_ok=True)
        if current is None:  # prima generazione: nessuna versione da salvare
            _remove_empty(staging)
            return
        _prune(dest, current)
        _safe_rmtree(prev)
        staging.rename(prev)
    except (OSError, Refused):
        raise Incomplete(f"La versione nuova è in uso, ma quella di prima è rimasta in {staging.name} invece che in "
                         f"{prev.name}: non cancellarla, il prossimo giro dello script la sistema.") from None


def replace(new: Path, dest: Path, wait_seconds: float = 1800) -> None:
    incoming = _index(new)
    if incoming is None:
        raise Refused(f"{new} non contiene una copia preparata.")
    _refuse_git(dest)
    files = _files(incoming)
    wait_closed(dest, wait_seconds)
    recover(dest)
    index = _check_dest(dest)
    _swap(new, files, dest, _files(index) if index else None)


def restore(dest: Path, wait_seconds: float = 1800) -> None:
    _refuse_git(dest)
    wait_closed(dest, wait_seconds)
    recover(dest)
    prev, held = _sibling(dest, ".precedente"), _sibling(dest, ".ripristino")
    index, old = _check_dest(dest), _index(prev)
    if index is None or old is None:
        raise Refused("Non c'è una versione precedente da rimettere.")
    current, files = _files(index), _files(old)
    try:
        prev.rename(held)  # così _swap può ricreare `.precedente` con la versione tolta
    except OSError:
        raise Refused(f"Non riesco a spostare {prev.name} (forse è aperta in un'altra finestra): chiudila e riprova. "
                      "Nessun file è cambiato.") from None
    try:
        _swap(held, files, dest, current)
    except Refused:
        try:
            held.rename(prev)
        except OSError:
            raise Broken(f"Ripristino non riuscito e la versione precedente è rimasta in {held.name}: non cancellarla, "
                         "rilancia lo script, che la rimette a posto.") from None
        raise
    try:
        _remove_empty(held)
    except OSError:
        say(f"Ripristino riuscito; la cartella vuota {held.name} si toglie al prossimo giro.")


def _run_replace(args: argparse.Namespace) -> int:
    replace(args.nuova, args.destinazione, args.attesa)
    say(f"Versione personale aggiornata in {args.destinazione}. Quella di prima è in "
          f"{args.destinazione.name}.precedente: per rimetterla, versione-personale.sh --ripristina.")
    return 0


def _run_recover(args: argparse.Namespace) -> int:
    if any(_sibling(args.destinazione, s).exists() for s in (".precedente-nuova", ".ripristino")):
        _refuse_git(args.destinazione)
        wait_closed(args.destinazione, args.attesa)
        recover(args.destinazione)
    return 0


def _run_restore(args: argparse.Namespace) -> int:
    restore(args.destinazione, args.attesa)
    say(f"Rimessa la versione precedente in {args.destinazione}; quella tolta è in {args.destinazione.name}.precedente.")
    return 0


def _guarded(run: Callable[[argparse.Namespace], int]) -> Callable[[argparse.Namespace], int]:
    def call(args: argparse.Namespace) -> int:
        try:
            return run(args)
        except Broken as exc:
            say(exc)
            return 5
        except Incomplete as exc:
            say(exc)
            return 4
        except AppOpen as exc:
            say(exc)
            return 3
        except Refused as exc:
            say(exc)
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
    rec = sub.add_parser("recupera")  # all'inizio di ogni giro, prima di cancellare la `.nuova` di un giro interrotto
    rec.add_argument("--destinazione", type=Path, required=True)
    rec.add_argument("--attesa", type=float, default=1800)
    rec.set_defaults(run=_guarded(_run_recover))
