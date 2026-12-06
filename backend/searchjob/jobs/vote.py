"""Voto da 1 a 10 derivato dal punteggio 0-100 (spec ridisegno §3.2): l'unica funzione, uguale al TypeScript.

`round()` di Python arrotonda al pari (65 → 6): qui «metà in su» con la divisione intera.
"""

from collections.abc import Sequence

VOTE_LABELS = ("Da evitare", "Pessimo", "Scarso", "Debole", "Sufficiente", "Discreto", "Buono", "Molto buono",
               "Ottimo", "Eccellente")
DEFAULT_VOTE_THRESHOLD = 7


def vote_from_score(score: int | float | None) -> int:
    """floor(score/10 + 0.5) tra 1 e 10; senza punteggio, 1."""
    if score is None or score != score:  # vuoto o NaN: 1, come in TypeScript
        return 1
    return max(1, min(10, (int(score) + 5) // 10))


def min_score_for_vote(vote: int) -> int:
    """Il punteggio più basso che ha almeno quel voto (voto 7 → 65)."""
    return 0 if vote <= 1 else min(100, 10 * vote - 5)


def vote_distribution(scores: Sequence[int | float | None]) -> list[int]:
    """Quanti annunci hanno ogni voto: 10 numeri, il primo è il voto 1 (Statistiche e Pannello)."""
    counts = [0] * 10
    for score in scores:
        counts[vote_from_score(score) - 1] += 1
    return counts


def threshold_from_score(old: int | None) -> int:
    """Conversione della soglia salvata come punteggio (70) nel voto (7); vuoto → 7."""
    return DEFAULT_VOTE_THRESHOLD if old is None else vote_from_score(old)
