"""Schema d'uscita del mappatore dei campi (spec 2026-12-07 §4.8), contratto della tappa C0.

Il ruolo `roles/mappatore_campi/` (I5) riceve la struttura del passo, senza valori, e per ogni campo (indice nella
lista ricevuta) restituisce un nome canonico di `fields.KINDS`, oppure `null`: il campo resta una domanda (§4.5).
Nessun altro campo: il modello non può restituire valori."""

from typing import Any

from searchjob.applications.forms.fields import KINDS

MAPPER_OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["fields"],
    "additionalProperties": False,
    "properties": {
        "fields": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["index", "canonical"],
                "additionalProperties": False,
                "properties": {
                    "index": {"type": "integer", "minimum": 0},
                    "canonical": {"type": ["string", "null"], "enum": [*KINDS, None]},
                },
            },
        },
    },
}
