"""Screenshot: ricodificati in WebP senza metadati, tetti su byte e pixel, nomi e percorsi solo del server."""

import io
import os
import sys
from pathlib import Path

import pytest
from PIL import Image

from searchjob import collaudo
from searchjob.collaudo import shots

SPY = "SPIA-exif-4K9"


def _png(width: int = 3200, height: int = 1000) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), (20, 120, 200)).save(out, "PNG")
    return out.getvalue()


def _jpeg_with_exif() -> bytes:
    exif = Image.Exif()
    exif[0x010E] = SPY  # ImageDescription
    exif[0x0112] = 6  # orientamento: ruotato di 90 gradi
    out = io.BytesIO()
    Image.new("RGB", (400, 200), (200, 10, 10)).save(out, "JPEG", exif=exif.tobytes())
    return out.getvalue()


def test_png_becomes_small_webp(reg: Path) -> None:
    r = collaudo.open_round(None)
    name = collaudo.save_shot(r, "AVV-01", _png())
    path = collaudo.shot_file(r, "AVV-01", name)
    with Image.open(path) as img:
        assert img.format == "WEBP" and max(img.size) == 1600 and img.size == (1600, 500)


def test_reduced_before_rotation_and_conversion(reg: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Rotazione e conversione lavorano sull'immagine già ridotta (memoria: un 36 Mpx convertito pesa ~150 MB)."""
    sizes: list[tuple[str, tuple[int, int]]] = []
    real_convert, real_transpose = Image.Image.convert, shots.ImageOps.exif_transpose

    def convert(self: Image.Image, *args: object, **kwargs: object) -> Image.Image:
        sizes.append(("convert", self.size))
        return real_convert(self, *args, **kwargs)  # type: ignore[arg-type]

    def transpose(img: Image.Image) -> Image.Image:
        sizes.append(("transpose", img.size))
        return real_transpose(img)

    monkeypatch.setattr(Image.Image, "convert", convert)
    monkeypatch.setattr(shots.ImageOps, "exif_transpose", transpose)
    r = collaudo.open_round(None)
    collaudo.save_shot(r, "AVV-01", _png())
    assert sizes and all(max(size) <= shots.MAX_SIDE for _, size in sizes), sizes
    assert shots.MAX_PIXELS <= 36_000_000


def test_large_jpeg_uses_draft(reg: Path) -> None:
    out = io.BytesIO()
    Image.new("RGB", (6400, 3200), (9, 9, 9)).save(out, "JPEG")
    r = collaudo.open_round(None)
    with Image.open(collaudo.shot_file(r, "AVV-01", collaudo.save_shot(r, "AVV-01", out.getvalue()))) as img:
        assert img.size == (1600, 800)


def test_exif_removed_and_orientation_applied(reg: Path) -> None:
    r = collaudo.open_round(None)
    path = collaudo.shot_file(r, "AVV-01", collaudo.save_shot(r, "AVV-01", _jpeg_with_exif()))
    data = path.read_bytes()
    assert SPY.encode() not in data and b"Exif" not in data
    with Image.open(path) as img:
        assert img.size == (200, 400) and len(img.getexif()) == 0


@pytest.mark.parametrize("data", [b"non sono un'immagine", b"\x89PNG\r\n\x1a\n" + b"0" * 100, b""])
def test_not_an_image_rejected(reg: Path, data: bytes) -> None:
    r = collaudo.open_round(None)
    with pytest.raises(collaudo.ShotNotImage):
        collaudo.save_shot(r, "AVV-01", data)


def test_gif_rejected(reg: Path) -> None:
    r = collaudo.open_round(None)
    out = io.BytesIO()
    Image.new("RGB", (10, 10)).save(out, "GIF")
    with pytest.raises(collaudo.ShotNotImage):
        collaudo.save_shot(r, "AVV-01", out.getvalue())


def test_too_many_bytes_rejected(reg: Path) -> None:
    r = collaudo.open_round(None)
    with pytest.raises(collaudo.ShotTooLarge):
        collaudo.save_shot(r, "AVV-01", b"0" * (shots.MAX_BYTES + 1))


def test_too_many_pixels_rejected(reg: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    r = collaudo.open_round(None)
    monkeypatch.setattr(shots, "MAX_PIXELS", 100 * 100)
    with pytest.raises(collaudo.ShotTooLarge):
        collaudo.save_shot(r, "AVV-01", _png(101, 100))


def test_unknown_item_rejected(reg: Path) -> None:
    r = collaudo.open_round(None)
    with pytest.raises(collaudo.UnknownItem):
        collaudo.save_shot(r, "ZZZ-99", _png(10, 10))


@pytest.mark.parametrize(("item_id", "name"), [
    ("AVV-01", "../giro.json"), ("..", "0123456789abcdef.webp"), ("AVV-01", "0123456789abcdef.png"),
    ("AVV-01", "0123456789abcdef.webp"),  # nome valido ma non salvato
])
def test_bad_names_and_paths_rejected(reg: Path, item_id: str, name: str) -> None:
    r = collaudo.open_round(None)
    collaudo.save_shot(r, "AVV-01", _png(10, 10))
    with pytest.raises(FileNotFoundError):
        collaudo.shot_file(r, item_id, name)


def test_link_out_of_registry_rejected(reg: Path, tmp_path: Path) -> None:
    """Nome e voce validi, ma la cartella della voce è un collegamento fuori dal registro: il percorso vero conta."""
    r = collaudo.open_round(None)
    outside = tmp_path / "fuori"
    outside.mkdir()
    (outside / "0123456789abcdef.webp").write_bytes(b"segreto")
    link = reg / "giri" / r.cartella / "screenshot" / "AVV-01"
    link.parent.mkdir(parents=True)
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(outside), str(link))  # niente privilegi, a differenza di un symlink
    else:
        link.symlink_to(outside, target_is_directory=True)
    try:
        with pytest.raises(FileNotFoundError):
            collaudo.shot_file(r, "AVV-01", "0123456789abcdef.webp")
    finally:
        if sys.platform == "win32":
            os.rmdir(link)  # toglie la giunzione, non la cartella di arrivo
        else:
            link.unlink()


def test_saved_shot_usable_in_attempt(reg: Path) -> None:
    r = collaudo.open_round(None)
    name = collaudo.save_shot(r, "AVV-01", _png(10, 10))
    a = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="difetto", screenshot=[name]))
    assert a.screenshot == [name]
    with pytest.raises(collaudo.UnknownShot):  # lo screenshot di un'altra voce non vale
        collaudo.record("capo", collaudo.AttemptIn(voce="AVV-02", esito="ok", screenshot=[name]))
