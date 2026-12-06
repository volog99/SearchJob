"""Testo per i confronti di Ctrl K: minuscolo e senza accenti («Città» e «citta» sono uguali)."""

import unicodedata


def fold(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", value or "") if not unicodedata.combining(c)).lower().strip()
