"""Candidature spontanee: aziende del settore vicino a casa (spec Candidature spontanee).

Interfaccia per gli altri moduli: riconoscimento del nome, aziende escluse e preferite (spec dell'invio §6.1, §6.6)."""

from searchjob.companies.dedup import SIMILAR, normalize_name
from searchjob.companies.exclusions import excluded
from searchjob.companies.preferred import preferred

__all__ = ["SIMILAR", "excluded", "normalize_name", "preferred"]
