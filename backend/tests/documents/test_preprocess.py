"""Preparazione delle foto prima dell'OCR (spec Fase 11 §A.3): prospettiva, inclinazione, scelta della versione
con la confidenza più alta. Immagini sintetiche, nessun OCR vero."""

import cv2
import numpy as np
import pytest
from PIL import Image

from searchjob.documents import ocr, preprocess


def _text_lines(width: int = 900, height: int = 600) -> np.ndarray:
    page = np.full((height, width), 255, np.uint8)
    for y in range(80, height - 80, 60):
        cv2.rectangle(page, (80, y), (width - 80, y + 18), 0, -1)  # «righe di testo»
    return page


def test_deskew_straightens_a_tilted_page() -> None:
    page = _text_lines()
    rot = cv2.getRotationMatrix2D((450, 300), 7, 1.0)
    tilted = cv2.warpAffine(page, rot, (900, 600), borderValue=255)
    assert abs(preprocess.skew_angle(tilted)) == pytest.approx(7, abs=1.5)
    assert abs(preprocess.skew_angle(preprocess.deskew(tilted))) < 1.5


def test_perspective_crops_the_photographed_sheet() -> None:
    photo = np.full((800, 1000, 3), 40, np.uint8)  # tavolo scuro
    sheet = np.array([[180, 90], [820, 130], [860, 720], [140, 690]], np.int32)
    cv2.fillPoly(photo, [sheet], (250, 250, 250))
    flat = preprocess.straighten_photo(photo)
    h, w = flat.shape[:2]
    assert 600 < w < 760 and 520 < h < 660  # solo il foglio, senza il tavolo


def test_small_images_are_enlarged() -> None:
    assert min(preprocess.variants(Image.new("L", (300, 200), 255))[0].shape) >= 1000


def test_best_variant_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ocr, "tesseract_available", lambda: True)
    monkeypatch.setattr(ocr, "_rotate_upright", lambda image: image)
    answers = iter([("testo sbiadito", 41.0), ("testo pulito", 92.0)])
    monkeypatch.setattr(ocr, "_ocr_variant", lambda image, psm: next(answers))
    assert ocr.ocr_best(Image.new("L", (1200, 900), 255)) == ("testo pulito", 92.0)
