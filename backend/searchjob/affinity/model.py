"""Modello locale `potion-multilingual-128M` (model2vec): si scarica una volta su richiesta dell'utente, resta in
`data/models/` e si carica solo quando serve. Senza modello l'affinità è spenta e nulla si rompe."""

import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from searchjob.core.files import FILES_DIR

MODEL_ID = "minishlab/potion-multilingual-128M"
IDLE_SECONDS = 600  # dopo 10 minuti senza uso il modello esce dalla memoria (~1,4 GB al caricamento, vettori su disco)

Encoder = Callable[[list[str]], np.ndarray]
_override: Encoder | None = None
_loaded: Any = None  # StaticModel, importato solo quando serve
_last_used = 0.0
_lock = threading.Lock()
on_release: list[Callable[[], None]] = []  # altro che esce dalla memoria insieme al modello (vettori ESCO)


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
                _loaded = load_static(model_dir())
            _last_used = time.monotonic()
            vectors = np.asarray(_loaded.encode(texts), dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.where(norms == 0, 1, norms)


def load_static(folder: Path) -> Any:
    """Carica il modello con la tabella dei vettori mappata dal file (np.memmap): resta su disco e in memoria
    entrano solo le righe usate. Misurato: stessi vettori di `from_pretrained`, ~0,5 GB in meno al caricamento.
    Se il file non ha la forma attesa si torna al caricamento normale."""
    import json
    import struct

    from model2vec import StaticModel  # import pesante: solo quando serve
    from tokenizers import Tokenizer

    try:
        path = folder / "model.safetensors"
        with path.open("rb") as f:
            size = struct.unpack("<Q", f.read(8))[0]
            info = json.loads(f.read(size))["embeddings"]
        dtype = {"F32": np.float32, "F16": np.float16}[info["dtype"]]
        vectors = np.memmap(path, dtype=dtype, mode="r", offset=8 + size + info["data_offsets"][0],
                            shape=tuple(info["shape"]))
        config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        return StaticModel(vectors=vectors, tokenizer=Tokenizer.from_file(str(folder / "tokenizer.json")),
                           normalize=config.get("normalize"))
    except (KeyError, ValueError, OSError):
        return StaticModel.from_pretrained(str(folder))


def release_idle() -> None:
    """Periodico: libera la memoria del modello se non si usa da un po'."""
    global _loaded
    with _lock:
        if _loaded is not None and time.monotonic() - _last_used > IDLE_SECONDS:
            _loaded = None
            for release in on_release:
                release()


def download(_payload: dict[str, Any]) -> dict[str, Any]:
    """Task «affinita.scarica»: solo il modello arriva dalla rete (Hugging Face), nessun dato dell'utente esce."""
    from huggingface_hub import snapshot_download

    from searchjob.core import tasks

    tasks.report(5, "Scarico il modello per l'affinità (circa 500 MB)")
    model_dir().mkdir(parents=True, exist_ok=True)
    snapshot_download(MODEL_ID, local_dir=str(model_dir()))
    tasks.report(100, "Modello pronto")
    return {"size_mb": size_mb()}
