"""Screenshot del collaudo: PNG, JPEG o WebP fino a 10 MB, ricodificati in WebP (1600 px al massimo, senza
metadati) con Pillow. Il nome lo sceglie il server, mai quello del file caricato; i percorsi restano nel registro."""

import io
import re
import secrets
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from searchjob.collaudo import store
from searchjob.collaudo.schemas import CollaudoRound

MAX_BYTES = 10 * 1024 * 1024
MAX_SIDE = 1600
MAX_PIXELS = 36_000_000  # tetto sui pixel prima della decodifica (un PNG piccolo può valere gigabyte in memoria)
FORMATS = {"PNG", "JPEG", "WEBP"}
_ITEM = re.compile(r"^[A-Z]+-\d{2,3}$")
_NAME = re.compile(r"^[0-9a-f]{16}\.webp$")


class ShotTooLarge(Exception):
    def __init__(self) -> None:
        super().__init__("Screenshot troppo grande: al massimo 10 MB")


class ShotNotImage(Exception):
    def __init__(self) -> None:
        super().__init__("Il file non è un'immagine PNG, JPEG o WebP leggibile")


def _reencode(data: bytes) -> bytes:
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.format not in FORMATS:
                raise ShotNotImage()
            if source.width * source.height > MAX_PIXELS:
                raise ShotTooLarge()
            if source.format == "JPEG":
                source.draft("RGB", (MAX_SIDE, MAX_SIDE))  # decodifica già ridotta (1/2, 1/4, 1/8)
            source.thumbnail((MAX_SIDE, MAX_SIDE))  # prima si riduce: rotazione e conversione sull'immagine piccola
            img = ImageOps.exif_transpose(source)  # orientamento applicato: poi l'EXIF non si copia
            img = img.convert("RGBA" if img.has_transparency_data else "RGB")
            out = io.BytesIO()
            img.save(out, "WEBP", quality=85)  # senza `exif=` né `icc_profile=`: nessun metadato
            return out.getvalue()
    except Image.DecompressionBombError:
        raise ShotTooLarge() from None
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError):
        raise ShotNotImage() from None


def save_shot(r: CollaudoRound, item_id: str, data: bytes) -> str:
    """Salva lo screenshot di una voce del giro e restituisce il nome da mettere nell'esito."""
    if len(data) > MAX_BYTES:
        raise ShotTooLarge()
    if item_id not in {i.id for i in store.items(r)}:
        raise store.UnknownItem(item_id, r.numero)
    webp = _reencode(data)
    folder = store.round_folder(r) / "screenshot" / item_id
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{secrets.token_hex(8)}.webp"
    tmp = folder / f".{name}.tmp"
    tmp.write_bytes(webp)
    tmp.replace(folder / name)
    return name


def shot_file(r: CollaudoRound, item_id: str, name: str) -> Path:
    """Percorso di uno screenshot salvato; `FileNotFoundError` per nomi non nostri o fuori dal registro."""
    if not _ITEM.fullmatch(item_id) or not _NAME.fullmatch(name):
        raise FileNotFoundError(name)
    path = (store.round_folder(r) / "screenshot" / item_id / name).resolve()
    if not path.is_relative_to(store.registry().resolve()) or not path.is_file():
        raise FileNotFoundError(name)
    return path
