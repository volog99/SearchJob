"""Modello locale `potion-multilingual-128M` (model2vec): si scarica una volta su richiesta dell'utente, resta in
`data/models/` e si carica solo quando serve. Senza modello l'affinità è spenta e nulla si rompe."""

import threading
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np

from searchjob.core.files import FILES_DIR

MODEL_ID = "minishlab/potion-multilingual-128M"
IDLE_SECONDS = 600  # dopo 10 minuti senza uso il modello esce dalla memoria (~0,5 GB, ~1,9 GB al caricamento)

Encoder = Callable[[list[str]], np.ndarray]
_override: Encoder | None = None
_loaded: object | None = None
_last_used = 0.0
_lock = threading.Lock()


def model_dir() -> Path:
    return FILES_DIR.parent / "models" / "potion-multilingual-128M"


def set_encoder(fn: Encoder | None) -> None:
    """Solo per i test: un codificatore finto al posto del modello."""
    global _override
    _override = fn


def available() -> bool:
    return _override is not None or (model_dir() / "model.safetensors").exists()


def size_mb() -> int:
    folder = model_dir()
    return sum(f.stat().st_size for f in folder.glob("*") if f.is_file()) // 2**20 if folder.exists() else 0


def encode(texts: list[str]) -> np.ndarray:
    """Vettori normalizzati (una riga per testo): il prodotto scalare è la somiglianza del coseno."""
    global _loaded, _last_used
    if _override is not None:
        vectors = np.asarray(_override(texts), dtype=np.float32)
    else:
        with _lock:
            if _loaded is None:
                from model2vec import StaticModel  # import pesante: solo quando serve

                _loaded = StaticModel.from_pretrained(str(model_dir()))
            _last_used = time.monotonic()
            vectors = np.asarray(_loaded.encode(texts), dtype=np.float32)  # type: ignore[attr-defined]
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.where(norms == 0, 1, norms)


def release_idle() -> None:
    """Periodico: libera la memoria del modello se non si usa da un po'."""
    global _loaded
    with _lock:
        if _loaded is not None and time.monotonic() - _last_used > IDLE_SECONDS:
            _loaded = None


def download(_payload: dict) -> dict:
    """Task «affinita.scarica»: solo il modello arriva dalla rete (Hugging Face), nessun dato dell'utente esce."""
    from huggingface_hub import snapshot_download

    from searchjob.core import tasks

    tasks.report(5, "Scarico il modello per l'affinità (circa 500 MB)")
    model_dir().mkdir(parents=True, exist_ok=True)
    snapshot_download(MODEL_ID, local_dir=str(model_dir()))
    tasks.report(100, "Modello pronto")
    return {"size_mb": size_mb()}
