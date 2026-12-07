"""Omonimi e vita privata (spec §5 «Omonimi», §7 «Persona»). Tappa N1.

I raccoglitori restituiscono prove `incerta`; il servizio chiama `apply` una volta per soggetto, prima della sintesi."""

from searchjob.inquiry.types import Evidence, Subject


def apply(subject: Subject, evidence: list[Evidence]) -> list[Evidence]:
    """Assegna `match` (`certa` con dominio o partita IVA, `probabile` con nome e città o settore, `incerta` col solo
    nome) e scarta: per la persona le prove senza `employer` né parole del reclutamento, i siti social personali,
    gli elenchi e gli estratti con parole di vita privata (`data/private_terms.yaml`). Non cambia l'ordine."""
    raise NotImplementedError
