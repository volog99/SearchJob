"""Campi del profilo che non vanno mai a un provider AI in cloud, nemmeno pseudonimizzati (spec invio automatico
avanzato §6.4, tappa I0): l'elenco tipizzato è uno solo e `run_role` lo applica prima della maschera, a qualunque
profondità del payload. Il confronto è sul nome della chiave, senza maiuscole, spazi, trattini e accenti."""

import unicodedata
from enum import StrEnum
from typing import Any


class CloudExcluded(StrEnum):
    """Nome della chiave già normalizzato (`_norm`): JSON Resume in inglese e le forme italiane dei moduli."""

    BIRTH_DATE = "birthdate"
    DATA_NASCITA = "datanascita"
    DATA_DI_NASCITA = "datadinascita"
    BIRTH_PLACE = "birthplace"
    LUOGO_NASCITA = "luogonascita"
    LUOGO_DI_NASCITA = "luogodinascita"
    CITIZENSHIP = "citizenship"
    NATIONALITY = "nationality"
    CITTADINANZA = "cittadinanza"
    NAZIONALITA = "nazionalita"
    ALBI = "albi"
    ALBO = "albo"
    ADDRESS = "address"
    INDIRIZZO = "indirizzo"
    POSTAL_CODE = "postalcode"
    CAP = "cap"
    TAX_CODE = "taxcode"
    CODICE_FISCALE = "codicefiscale"


CLOUD_EXCLUDED_BASICS: frozenset[CloudExcluded] = frozenset(CloudExcluded)


def _norm(key: str) -> str:
    plain = "".join(c for c in unicodedata.normalize("NFD", key) if not unicodedata.combining(c))
    return "".join(c for c in plain.lower() if c.isalnum())


def excluded(key: Any) -> bool:
    return isinstance(key, str) and _norm(key) in CLOUD_EXCLUDED_BASICS


def drop_excluded(value: Any) -> Any:
    """Il payload senza le chiavi di `CLOUD_EXCLUDED_BASICS`, a ogni livello di dizionari e liste; il resto com'è."""
    if isinstance(value, dict):
        return {k: drop_excluded(v) for k, v in value.items() if not excluded(k)}
    if isinstance(value, list | tuple):
        return [drop_excluded(v) for v in value]
    return value
