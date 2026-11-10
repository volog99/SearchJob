"""Estrazione del testo: compatibilità con il lettore unico `documents.readers` (spec Fase 11 §A)."""

from searchjob.documents.readers import IMAGE_EXT, read

__all__ = ["IMAGE_EXT", "extract_text"]


def extract_text(data: bytes, filename: str) -> str:
    return read(data, filename).text
