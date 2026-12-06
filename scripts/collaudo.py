#!/usr/bin/env python3
"""Script della sessione «collaudo»: segna gli esiti della colonna «carlo» sulla copia (porta 8010).

Sola libreria standard, non importa `searchjob` (i nomi sono copiati qui e il test li confronta con il backend).
Uso: py -3 -I scripts/collaudo.py [--porta 8010] [--registro <cartella>] <comando> ...   (Linux: python3 -I)
Comandi: inizia, esito, stato, giro-nuovo, copia, pubblica. Il registro si prende da `--registro` o da
`SEARCHJOB_COLLAUDO_DIR`; la chiave locale sta in `<registro>/.chiave-carlo` e non si stampa mai.
Nessun comando scarica note, titoli o screenshot del capo: `stato` e `pubblica` mostrano solo id, esiti e numeri di PR.
"""
import argparse
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO

# Nomi copiati dal backend (`searchjob.collaudo`); `test_collaudo_cli.py` li confronta.
KEY_HEADER = "X-Collaudo-Chiave"
KEY_FILE = ".chiave-carlo"
API = "/api/v1/collaudo"
COLUMN = "carlo"
OUTCOMES = ("ok", "difetto", "attesa", "bloccata", "saltata", "tolta")
SEVERITIES = ("banale", "medio", "grave", "critico")
CAUSES = ("app", "prova", "ambiente")
REASONS = ("prova", "riprova", "correzione")
DEFAULT_PORT = 8010
TIMEOUT = 30
# Valori di `stato` della checklist pubblicata (gli stessi di sempre; la pagina li riconosce dal simbolo).
LABELS = {"ok": "✅", "difetto": "❌", "attesa": "⏸", "bloccata": "⏸", "saltata": "saltata", "tolta": "tolta"}
NOT_DONE = "da fare"


def say(text: str, stream: TextIO | None = None) -> None:
    (stream or sys.stdout).write(text + "\n")


class CliError(Exception):
    """Errore da dire all'utente in italiano, senza nomi di eccezioni."""


def registry_dir(arg: str | None) -> Path:
    value = arg or os.environ.get("SEARCHJOB_COLLAUDO_DIR")
    if not value:
        raise CliError("Registro non indicato: usa --registro oppure la variabile SEARCHJOB_COLLAUDO_DIR")
    path = Path(value)
    if not path.is_dir():
        raise CliError(f"Registro del collaudo non disponibile: la cartella {path} non esiste")
    return path


def read_key(registry: Path) -> str:
    try:
        key = (registry / KEY_FILE).read_text(encoding="utf-8").strip()
    except OSError:
        raise CliError("Chiave del collaudo non trovata: avvia il server della copia (colonna «carlo») e riprova") from None
    if not key:
        raise CliError("Chiave del collaudo vuota: riavvia il server della copia")
    return key


class Client:
    def __init__(self, port: int, key: str) -> None:
        self.base = f"http://127.0.0.1:{port}{API}"
        self.port = port
        self._key = key

    def call(self, method: str, path: str, body: dict[str, object] | None = None, *, raw: bytes | None = None,
             content_type: str = "application/json") -> dict[str, object]:
        data = raw if raw is not None else (json.dumps(body).encode("utf-8") if body is not None else None)
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header(KEY_HEADER, self._key)
        if data is not None:
            req.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - solo http://127.0.0.1
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise CliError(_http_message(exc)) from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise CliError(f"Il server della copia non risponde sulla porta {self.port}: è avviato?") from None
        except ValueError:
            raise CliError("Risposta del server non leggibile") from None


def _http_message(exc: urllib.error.HTTPError) -> str:
    try:
        detail = json.loads(exc.read().decode("utf-8")).get("detail")
    except (ValueError, OSError, AttributeError):
        detail = None
    hint = " (controlla id e numeri)" if exc.code == 422 else ""
    if isinstance(detail, str) and detail:
        return detail + hint
    if exc.code == 422:
        return "Dati non validi" + hint
    if exc.code == 401:
        return "Chiave del collaudo non valida: riavvia il server della copia"
    if exc.code == 503:
        return "Registro del collaudo non disponibile"
    return f"Richiesta rifiutata dal server (codice {exc.code})"


def multipart(fields: dict[str, str], file_name: str, file_bytes: bytes, file_type: str) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts: list[bytes] = []
    for name, value in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{file_name}"\r\n'
                  f"Content-Type: {file_type}\r\n\r\n").encode() + file_bytes + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


# --- comandi -----------------------------------------------------------------------------------------------------

def cmd_inizia(c: Client, args: argparse.Namespace) -> int:
    c.call("POST", "/inizio", {"voce": args.voce, "colonna": COLUMN})
    say(f"Inizio segnato per {args.voce}")
    return 0


def _upload(c: Client, voce: str, path: str) -> str:
    p = Path(path)
    try:
        data = p.read_bytes()
    except OSError:
        raise CliError(f"Screenshot non leggibile: {p.name}") from None
    kind = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    body, ctype = multipart({"voce": voce, "colonna": COLUMN}, p.name, data, kind)
    return str(c.call("POST", "/screenshot", raw=body, content_type=ctype)["nome"])


def cmd_esito(c: Client, args: argparse.Namespace) -> int:
    shots = [_upload(c, args.voce, s) for s in args.screenshot or []]
    defect = {k: v for k, v in (("gravita", args.gravita), ("causa", args.causa), ("titolo", args.titolo),
                                 ("pr", args.pr)) if v is not None}
    body: dict[str, object] = {"voce": args.voce, "colonna": COLUMN, "esito": args.esito, "motivo": args.motivo,
                               "screenshot": shots}
    for key, value in (("nota", args.nota), ("bloccata_da", args.bloccata_da), ("dopo_pr", args.dopo_pr)):
        if value is not None:
            body[key] = value
    if defect:
        body["difetto"] = defect
    done = c.call("POST", "/esiti", body)
    say(f"{args.voce}: {args.esito} (prova {done.get('prova')})")
    return 0


def _states(c: Client) -> tuple[dict[str, object], dict[str, str], dict[str, dict[str, object]]]:
    items = c.call("GET", "/voci")
    groups = {str(v["id"]): str(v["g"]) for v in items.get("voci", [])}  # type: ignore[union-attr]
    states = {str(s["voce"]): s for s in c.call("GET", "/stato").get("stati", [])}  # type: ignore[union-attr]
    return items, groups, states


def _outcome(state: dict[str, object] | None, column: str) -> str | None:
    attempt = (state or {}).get(column)
    return str(attempt["esito"]) if isinstance(attempt, dict) else None  # type: ignore[index]


def cmd_stato(c: Client, args: argparse.Namespace) -> int:
    items, groups, states = _states(c)
    giro = items.get("giro")
    if not isinstance(giro, dict):
        say("Nessun giro aperto: usa «giro-nuovo»")
        return 0
    voci = [v for v in items["voci"] if not v["tolta"] and (not args.gruppo or v["g"] == args.gruppo)]  # type: ignore[union-attr]
    counts: dict[str, int] = {}
    for v in voci:
        out = _outcome(states.get(v["id"]), COLUMN) or NOT_DONE
        counts[out] = counts.get(out, 0) + 1
    label = f" gruppo {args.gruppo}" if args.gruppo else ""
    summary = ", ".join(f"{k} {n}" for k, n in sorted(counts.items()))
    say(f"Giro {giro['numero']}{label}: {len(voci)} voci. Carlo: {summary or 'nessuna'}")
    if args.difetti:
        for v in voci:
            attempt = (states.get(v["id"]) or {}).get(COLUMN)
            if isinstance(attempt, dict) and attempt.get("esito") == "difetto":
                d = attempt.get("difetto") or {}
                say(f"{v['id']} {d.get('gravita') or '-'} PR {d.get('pr') or '-'}")
    return 0


def cmd_giro_nuovo(c: Client, _args: argparse.Namespace) -> int:
    r = c.call("POST", "/giri", {})
    say(f"Giro {r.get('numero')} aperto")
    return 0


def _current_round_dir(registry: Path) -> Path:
    found = [p for p in (registry / "giri").glob("*") if p.is_dir() and p.name.split("-")[0].isdigit()]
    if not found:
        raise CliError("Nessun giro da copiare: usa «giro-nuovo»")
    return max(found, key=lambda p: int(p.name.split("-")[0]))


def cmd_copia(registry: Path, _args: argparse.Namespace) -> int:
    giro = _current_round_dir(registry)
    out = registry / "copie"
    out.mkdir(exist_ok=True)
    target = out / f"{giro.name}-{datetime.now(UTC).astimezone().strftime('%Y%m%d-%H%M%S')}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(giro.rglob("*")):
            if f.is_file() and not f.name.startswith(KEY_FILE):
                z.write(f, f"{giro.name}/{f.relative_to(giro).as_posix()}")
    say(f"Copia del giro in {target}")
    return 0


def _prs(*states: object) -> list[int]:
    found: set[int] = set()
    for attempt in states:
        if isinstance(attempt, dict):
            for n in ((attempt.get("difetto") or {}).get("pr"), attempt.get("dopo_pr")):  # type: ignore[union-attr]
                if isinstance(n, int):
                    found.add(n)
    return sorted(found)


def cmd_pubblica(c: Client, args: argparse.Namespace) -> int:
    """`checklist.json` e `meta.json` per la pagina di claude.ai: schema chiuso, mai note né titoli."""
    items, _groups, states = _states(c)
    giro = items.get("giro")
    if not isinstance(giro, dict):
        raise CliError("Nessun giro aperto: usa «giro-nuovo»")
    rows = []
    for v in items["voci"]:  # type: ignore[union-attr]
        st = states.get(v["id"])
        carlo, capo = _outcome(st, "carlo"), _outcome(st, "capo")
        rows.append({
            "id": v["id"], "g": v["g"], "pagina": v["pagina"], "elemento": v["elemento"], "tipo": v["tipo"],
            "prova": (v["passi"] or [""])[0], "atteso": v["atteso"], "esterno": v["esterno"], "api": v["api"],
            "stato": "tolta" if v["tolta"] else LABELS.get(carlo or "", NOT_DONE),
            "capo": LABELS.get(capo or "", NOT_DONE),
            "pr": _prs((st or {}).get("carlo"), (st or {}).get("capo")),
            "nota": "",
        })
    out = Path(args.cartella)
    out.mkdir(parents=True, exist_ok=True)
    (out / "checklist.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    meta = {"aggiornato": datetime.now(UTC).astimezone().strftime("%d/%m/%Y %H:%M"), "fase": f"Giro {giro['numero']}"}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    say(f"Pubblicate {len(rows)} voci in {out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="collaudo.py", description=__doc__.splitlines()[0] if __doc__ else None)
    p.add_argument("--porta", type=int, default=DEFAULT_PORT, help="porta della copia (di serie 8010)")
    p.add_argument("--registro", help="cartella del registro (di serie SEARCHJOB_COLLAUDO_DIR)")
    sub = p.add_subparsers(dest="comando", required=True)
    s = sub.add_parser("inizia", help="segna l'inizio della prova")
    s.add_argument("voce")
    s = sub.add_parser("esito", help="segna l'esito di una voce")
    s.add_argument("voce")
    s.add_argument("esito", choices=OUTCOMES)
    s.add_argument("--nota")
    s.add_argument("--gravita", choices=SEVERITIES)
    s.add_argument("--causa", choices=CAUSES)
    s.add_argument("--titolo")
    s.add_argument("--pr", type=int)
    s.add_argument("--dopo-pr", type=int)
    s.add_argument("--bloccata-da")
    s.add_argument("--motivo", choices=REASONS, default="prova")
    s.add_argument("--screenshot", nargs="+", metavar="FILE")
    s = sub.add_parser("stato", help="riepilogo breve, senza note né titoli")
    s.add_argument("--gruppo")
    s.add_argument("--difetti", action="store_true")
    sub.add_parser("giro-nuovo", help="apre un giro nuovo")
    sub.add_parser("copia", help="zip del giro corrente in <registro>/copie/")
    s = sub.add_parser("pubblica", help="checklist.json e meta.json per la pagina pubblica")
    s.add_argument("cartella")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        registry = registry_dir(args.registro)
        if args.comando == "copia":
            return cmd_copia(registry, args)
        client = Client(args.porta, read_key(registry))
        handler = {"inizia": cmd_inizia, "esito": cmd_esito, "stato": cmd_stato, "giro-nuovo": cmd_giro_nuovo,
                   "pubblica": cmd_pubblica}[args.comando]
        return handler(client, args)
    except CliError as exc:
        say(str(exc), sys.stderr)
        return 1
    except (KeyError, TypeError):
        say("Risposta del server non attesa: la copia gira su una versione diversa?", sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
