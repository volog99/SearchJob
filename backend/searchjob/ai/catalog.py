"""Catalogo dei modelli (catalog/models.yaml)."""

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel

CATALOG_PATH = Path(__file__).resolve().parents[3] / "catalog" / "models.yaml"


class ModelInfo(BaseModel):
    id: str
    provider: str
    vision: bool = False
    tool_use: bool = False
    web_search: bool = False
    context: int = 8000
    quality: dict[str, int]
    price_in: float = 0.0
    price_out: float = 0.0
    cache_read_factor: float = 0.1  # prezzo della lettura dalla cache rispetto all'input (0,05 sui modelli 5.5)
    local: bool = False
    roles: list[str] = []  # se non vuoto, il modello entra nella catena solo di questi ruoli (es. NuExtract)

    def serves(self, role: str) -> bool:
        return not self.roles or role in self.roles


@lru_cache
def load_catalog() -> list[ModelInfo]:
    data = yaml.safe_load(CATALOG_PATH.read_text(encoding="utf-8"))
    return [ModelInfo(**m) for m in data["models"]]
