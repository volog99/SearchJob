"""Annunci e fonti. Interfaccia per gli altri moduli: qui solo funzioni con import ritardati (gli adattatori delle
fonti importano questo pacchetto)."""

import logging
from collections.abc import Iterable
from typing import Any

log = logging.getLogger(__name__)


def delete_raw_data(source_ids: Iterable[Any]) -> None:
    """Cancella i dati grezzi delle fonti eliminate (spec js-formati §6). «Best effort», da chiamare dopo il commit:
    una cartella bloccata non annulla l'eliminazione (la toglie comunque la scadenza di 7 giorni)."""
    from searchjob.jobs import rawdata

    for source_id in source_ids:
        try:
            rawdata.delete(source_id)
        except OSError:
            log.warning("Dati grezzi della fonte %s non cancellati", source_id)
