"""Statistica degli esperimenti, in locale (spec Analisi dei risultati §3.3).

Modello Beta-Binomiale con prior Beta(1,1): probabilità che una variante superi l'altra, con la formula
esatta di Evan Miller («Formulas for Bayesian A/B Testing»), senza scipy."""

from math import exp, lgamma

Counts = tuple[int, int]  # (successi, candidature)


def _log_beta(a: float, b: float) -> float:
    return lgamma(a) + lgamma(b) - lgamma(a + b)


def prob_better(a: Counts, b: Counts) -> float:
    """P(tasso di B > tasso di A)."""
    alpha_a, beta_a = a[0] + 1, a[1] - a[0] + 1
    alpha_b, beta_b = b[0] + 1, b[1] - b[0] + 1
    total = 0.0
    for i in range(alpha_b):
        total += exp(_log_beta(alpha_a + i, beta_a + beta_b) - _log_beta(1 + i, beta_b)
                     - _log_beta(alpha_a, beta_a)) / (beta_b + i)
    return min(1.0, max(0.0, total))


def decide(a: Counts, b: Counts, min_n: int = 15, threshold: float = 0.9, cap: int = 40) -> str:
    """«insufficient» sotto il minimo; vincitore oltre la soglia; «no_difference» al tetto; altrimenti «running»."""
    if min(a[1], b[1]) < min_n:
        return "insufficient"
    p = prob_better(a, b)
    if p >= threshold:
        return "winner:B"
    if 1 - p >= threshold:
        return "winner:A"
    if min(a[1], b[1]) >= cap:
        return "no_difference"
    return "running"
