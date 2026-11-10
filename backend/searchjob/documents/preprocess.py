"""Preparazione delle foto e delle scansioni prima dell'OCR (spec Fase 11 §A.3), tutto sul PC con OpenCV.

Foglio fotografato → prospettiva corretta, ombre tolte, testo raddrizzato; poi due versioni (grigio e bianco/nero):
l'OCR tiene quella con la confidenza più alta. Ricette dalla documentazione di OpenCV e Tesseract.
"""

import cv2
import numpy as np
from PIL import Image, ImageOps

MIN_LONG_SIDE = 2000  # Tesseract legge meglio intorno ai 300 DPI di una pagina A4
MAX_SCALE = 6.0
SKEW_RANGE = 15.0


def _order(points: np.ndarray) -> np.ndarray:
    """Angoli in ordine: in alto a sinistra, in alto a destra, in basso a destra, in basso a sinistra."""
    pts = points.reshape(4, 2).astype("float32")
    s, d = pts.sum(axis=1), np.diff(pts, axis=1).ravel()
    return np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], dtype="float32")


def straighten_photo(image: np.ndarray) -> np.ndarray:
    """Se nella foto c'è un foglio (il contorno più grande con 4 lati) lo ritaglia e lo mette in piano."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    _, mask = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return image
    biggest = max(contours, key=cv2.contourArea)
    area_share = cv2.contourArea(biggest) / float(gray.shape[0] * gray.shape[1])
    quad = cv2.approxPolyDP(biggest, 0.02 * cv2.arcLength(biggest, True), True)
    if len(quad) != 4 or not 0.2 < area_share < 0.97:  # niente foglio, o è già tutta la foto
        return image
    tl, tr, br, bl = corners = _order(quad)
    width = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    height = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    target = np.array([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]], dtype="float32")
    return cv2.warpPerspective(image, cv2.getPerspectiveTransform(corners, target), (width, height))


def remove_shadows(gray: np.ndarray) -> np.ndarray:
    background = cv2.medianBlur(cv2.dilate(gray, np.ones((7, 7), np.uint8)), 21)
    return cv2.normalize(255 - cv2.absdiff(gray, background), None, 0, 255, cv2.NORM_MINMAX)


def _rotate(gray: np.ndarray, angle: float) -> np.ndarray:
    h, w = gray.shape[:2]
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(gray, matrix, (w, h), flags=cv2.INTER_LINEAR, borderValue=255)


def skew_angle(gray: np.ndarray) -> float:
    """Inclinazione delle righe di testo (gradi, antiorario): la rotazione che rende più netti i profili delle righe."""
    small = cv2.resize(gray, None, fx=min(1.0, 800 / gray.shape[1]), fy=min(1.0, 800 / gray.shape[1]))
    ink = (small < 128).astype(np.float32)
    best, best_score = 0.0, -1.0
    for angle in np.arange(-SKEW_RANGE, SKEW_RANGE + 0.01, 0.5):
        rows = (_rotate((1 - ink) * 255, -angle) < 128).sum(axis=1).astype(np.float64)
        score = float(np.var(rows))
        if score > best_score:
            best, best_score = float(angle), score
    return best


def deskew(gray: np.ndarray) -> np.ndarray:
    angle = skew_angle(gray)
    return gray if abs(angle) < 0.5 else _rotate(gray, -angle)


def variants(image: Image.Image) -> list[np.ndarray]:
    """Le versioni da dare all'OCR: grigia pulita e bianco/nero (Tesseract a volte legge meglio l'una o l'altra)."""
    rgb = np.array(ImageOps.exif_transpose(image).convert("RGB"))
    page = straighten_photo(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
    gray = cv2.cvtColor(page, cv2.COLOR_BGR2GRAY)
    scale = min(MAX_SCALE, MIN_LONG_SIDE / max(gray.shape))
    if scale > 1:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    clean = deskew(remove_shadows(gray))
    binary = cv2.adaptiveThreshold(clean, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 12)
    return [clean, binary]
