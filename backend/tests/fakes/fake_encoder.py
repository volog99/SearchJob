"""Codificatore finto per l'affinità in locale: vettori dalle parole (sacchetto con hash), senza modello né rete."""

import hashlib
import re

import numpy as np

DIM = 64


def fake_encode(texts: list[str]) -> np.ndarray:
    out = np.zeros((len(texts), DIM), dtype=np.float32)
    for i, text in enumerate(texts):
        for word in re.findall(r"\w{3,}", text.lower()):
            out[i, int(hashlib.md5(word[:6].encode()).hexdigest(), 16) % DIM] += 1.0
    return out
