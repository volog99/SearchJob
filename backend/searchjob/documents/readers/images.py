"""Foto e immagini (spec Fase 11 §A.3, §A.6): HEIC del telefono e TIFF su più pagine compresi."""

from PIL import ImageOps, ImageSequence

from searchjob.documents import ocr

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".heic", ".heif", ".gif"}
MAX_FRAMES = 30


def read_image(data: bytes) -> tuple[str, float]:
    image = ocr.open_image(data)
    texts: list[str] = []
    confidences: list[float] = []
    for index, frame in enumerate(ImageSequence.Iterator(image)):
        if index >= MAX_FRAMES:
            break
        text, conf = ocr.ocr_best(ImageOps.exif_transpose(frame.copy()))
        texts.append(text)
        confidences.append(conf)
    return "\n\n".join(t for t in texts if t).strip(), round(sum(confidences) / len(confidences), 1)
