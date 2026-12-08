"""Interfaccia pubblica di «Risultati» per gli altri moduli: varianti A/B, soglia imparata, nomi dei canali."""

from searchjob.insights.experiments import FORM_EXPERIMENTS, assign, param_for
from searchjob.insights.learning import tune_min_vote
from searchjob.insights.metrics import CHANNELS

__all__ = ["CHANNELS", "FORM_EXPERIMENTS", "assign", "param_for", "tune_min_vote"]
