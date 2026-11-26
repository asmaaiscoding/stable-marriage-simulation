"""Mesures de satisfaction des élèves et des établissements.

1) Satisfaction individuelle — une formule unique pour les deux côtés.
   Un agent de capacité q (q = 1 pour un élève, q_s pour une école) peut être
   associé à L partenaires possibles (L = m écoles pour un élève, L = n élèves
   pour une école). Soient r_1 < r_2 < ... les rangs, dans sa liste, des
   partenaires obtenus ; une place non pourvue compte comme le rang L + 1
   (« pire que tout partenaire acceptable »). Avec q' = min(q, L) :

        S = (1/q') * Σ_{k=1..q'} [ 1 - (r_k - k) / (L + 1 - k) ]

   Le k-ième meilleur partenaire ne peut pas avoir un rang meilleur que k ;
   (r_k - k) est donc son « retard » par rapport à l'idéal, divisé par le
   retard maximal possible (L + 1 - k). Propriétés :
     - S = 1  <=> l'agent obtient exactement ses q' premiers choix ;
     - S = 0  <=> aucune place n'est pourvue ;
     - pour un élève : S = 1 - (r - 1)/m ; 1er vœu -> 1, dernier -> 1/m,
       non affecté -> 0. C'est un score de Borda normalisé.

2) Satisfaction collective — opérateurs d'agrégation vus en cours (Part 3/4) :
     - moyenne           : point de vue utilitariste (« tendance majoritaire », Σ) ;
     - minimum           : point de vue égalitariste (MAX sur les distances) ;
     - leximin           : MAX généralisé (GMAX), pour comparer deux affectations ;
     - écart-type, Gini  : dispersion / équité de la répartition.
"""

from __future__ import annotations

import statistics
from typing import Optional, Sequence

from .modele import Affectation, Instance, admis_par_ecole


# ---------------------------------------------------------------------- #
# Satisfaction individuelle
# ---------------------------------------------------------------------- #
def score_rangs(rangs: Sequence[int], capacite: int, nb_partenaires: int) -> Optional[float]:
    """Formule générale S ci-dessus. Renvoie None si l'agent ne peut rien recevoir."""
    q = min(capacite, nb_partenaires)
    if q <= 0:
        return None
    L = nb_partenaires
    r = sorted(rangs)[:q] + [L + 1] * (q - len(rangs))
    return sum(1 - (r[k - 1] - k) / (L + 1 - k) for k in range(1, q + 1)) / q


def rang_eleve(inst: Instance, aff: Affectation, i: str) -> Optional[int]:
    """Rang (1 = premier vœu) de l'école obtenue par i, ou None s'il n'est pas affecté."""
    s = aff[i]
    return None if s is None else inst.rang_voeu[i][s]


def satisfaction_eleve(inst: Instance, aff: Affectation, i: str) -> float:
    r = rang_eleve(inst, aff, i)
    return score_rangs([] if r is None else [r], 1, inst.m)  # type: ignore[return-value]


def satisfactions_eleves(inst: Instance, aff: Affectation) -> dict[str, float]:
    return {i: satisfaction_eleve(inst, aff, i) for i in inst.eleves}


def satisfactions_ecoles(inst: Instance, aff: Affectation) -> dict[str, float]:
    """Satisfaction de chaque école (les écoles de capacité nulle sont ignorées)."""
    resultat = {}
    for s, admis in admis_par_ecole(inst, aff).items():
        rangs = [inst.rang_priorite[s][i] for i in admis]
        score = score_rangs(rangs, inst.capacites[s], inst.n)
        if score is not None:
            resultat[s] = score
    return resultat


# ---------------------------------------------------------------------- #
# Agrégation
# ---------------------------------------------------------------------- #
def gini(valeurs: Sequence[float]) -> float:
    """Indice de Gini (0 = parfaite égalité, ->1 = très inégal)."""
    x = sorted(valeurs)
    n, total = len(x), sum(x)
    if n == 0 or total == 0:
        return 0.0
    return (2 * sum(k * v for k, v in enumerate(x, start=1))) / (n * total) - (n + 1) / n


def comparer_leximin(a: Sequence[float], b: Sequence[float]) -> int:
    """Compare deux vecteurs de satisfactions selon le leximin.

    On trie chaque vecteur par ordre croissant et on compare
    lexicographiquement : on améliore d'abord le sort du plus mal loti.
    Renvoie 1 si a est strictement meilleur, -1 si b l'est, 0 en cas d'égalité.
    (Équivalent à l'opérateur GMAX du cours appliqué aux « distances » 1 - S.)
    """
    for x, y in zip(sorted(a), sorted(b)):
        if abs(x - y) > 1e-12:
            return 1 if x > y else -1
    return 0


def _stats(prefixe: str, valeurs: list[float]) -> dict[str, float]:
    if not valeurs:
        return {}
    return {
        f"{prefixe}_satisfaction_moyenne": statistics.fmean(valeurs),
        f"{prefixe}_satisfaction_min": min(valeurs),
        f"{prefixe}_satisfaction_ecart_type": statistics.pstdev(valeurs),
        f"{prefixe}_gini": gini(valeurs),
    }


def distribution_rangs(inst: Instance, aff: Affectation) -> dict[Optional[int], int]:
    """Nombre d'élèves ayant obtenu leur vœu de rang r (clé None = non affecté)."""
    distribution: dict[Optional[int], int] = {}
    for i in inst.eleves:
        r = rang_eleve(inst, aff, i)
        distribution[r] = distribution.get(r, 0) + 1
    return distribution


def resume_satisfaction(inst: Instance, aff: Affectation) -> dict[str, float]:
    """Indicateurs agrégés pour les élèves et pour les établissements."""
    resume: dict[str, float] = {}

    # --- Élèves ---
    sat_e = list(satisfactions_eleves(inst, aff).values())
    resume.update(_stats("eleves", sat_e))
    rangs = [r for i in inst.eleves if (r := rang_eleve(inst, aff, i)) is not None]
    n = inst.n
    resume["eleves_rang_moyen"] = statistics.fmean(rangs) if rangs else float("nan")
    resume["eleves_rang_pire"] = max(rangs) if rangs else float("nan")
    resume["eleves_pct_voeu1"] = 100 * sum(r == 1 for r in rangs) / n if n else 0.0
    resume["eleves_pct_top3"] = 100 * sum(r <= 3 for r in rangs) / n if n else 0.0
    resume["eleves_pct_non_affectes"] = 100 * (n - len(rangs)) / n if n else 0.0

    # --- Établissements ---
    sat_s = list(satisfactions_ecoles(inst, aff).values())
    resume.update(_stats("ecoles", sat_s))
    admis = admis_par_ecole(inst, aff)
    rangs_admis = [inst.rang_priorite[s][i] for s, l in admis.items() for i in l]
    resume["ecoles_rang_moyen_admis"] = statistics.fmean(rangs_admis) if rangs_admis else float("nan")
    capacite_utile = sum(min(q, n) for q in inst.capacites.values())
    resume["ecoles_taux_remplissage"] = (
        100 * len(rangs_admis) / capacite_utile if capacite_utile else 0.0)

    if sat_e and sat_s:
        resume["ecart_eleves_moins_ecoles"] = (resume["eleves_satisfaction_moyenne"]
                                               - resume["ecoles_satisfaction_moyenne"])
    return resume
