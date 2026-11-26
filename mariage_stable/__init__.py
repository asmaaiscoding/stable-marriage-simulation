"""Analyse de l'algorithme du mariage stable (projet « Aide à la décision » 2026-2027)."""

from .acceptation_differee import Resultat, acceptation_differee
from .boston import boston
from .generation import exemple_cours, generer_instance
from .modele import Affectation, Instance, admis_par_ecole
from .satisfaction import resume_satisfaction
from .verification import est_stable, paires_bloquantes

__all__ = [
    "Affectation", "Instance", "Resultat", "acceptation_differee", "admis_par_ecole",
    "boston", "est_stable", "exemple_cours", "generer_instance", "paires_bloquantes",
    "resume_satisfaction",
]
