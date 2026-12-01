"""Génération aléatoire d'instances (préférences des élèves et des établissements).

Modèle « popularité + bruit » (un paramètre de corrélation par côté) :
  - chaque école s reçoit une popularité commune P_s ~ U(0, 1) ;
    l'élève i lui attribue l'utilité  u_i(s) = α · P_s + (1 - α) · ε_is,
    avec un bruit individuel ε_is ~ U(0, 1), puis classe les écoles par
    utilité décroissante ;
  - symétriquement, chaque élève i reçoit une « note » commune N_i ~ U(0, 1)
    et l'école s calcule  v_s(i) = β · N_i + (1 - β) · η_si.

Cas particuliers :
  α = 0  : préférences indépendantes et uniformes (toutes les permutations
           sont équiprobables) — modèle classique de la littérature ;
  α = 1  : tous les élèves ont la même liste (une « liste maîtresse »),
           ce qui maximise la concurrence entre élèves.

Toutes les tirages passent par un générateur random.Random(graine) local :
la même graine redonne exactement la même instance.
"""

from __future__ import annotations

import random
from typing import Optional

from .modele import Instance


def repartir_capacites(total: int, m: int) -> list[int]:
    """Répartit `total` places entre m écoles de façon aussi égale que possible."""
    base, reste = divmod(total, m)
    return [base + (1 if k < reste else 0) for k in range(m)]


def _classement(objets: list[str], commun: dict[str, float], poids: float,
                rng: random.Random) -> list[str]:
    utilite = {o: poids * commun[o] + (1 - poids) * rng.random() for o in objets}
    return sorted(objets, key=lambda o: -utilite[o])


def generer_instance(n_eleves: int, n_ecoles: int, *,
                     ratio_capacite: float = 1.0,
                     capacites: Optional[list[int]] = None,
                     correlation_eleves: float = 0.0,
                     correlation_ecoles: float = 0.0,
                     longueur_voeux: Optional[int] = None,
                     graine: Optional[int] = None) -> Instance:
    """Génère une instance aléatoire.

    n_eleves, n_ecoles    : tailles des deux côtés ;
    ratio_capacite        : nombre total de places / nombre d'élèves (ignoré si
                            `capacites` est fourni) ;
    correlation_eleves    : α (corrélation des vœux des élèves), dans [0, 1] ;
    correlation_ecoles    : β (corrélation des priorités des écoles), dans [0, 1] ;
    longueur_voeux        : nombre maximal de vœux par élève (None = liste complète) ;
    graine                : graine aléatoire (reproductibilité).
    """
    if n_eleves < 0 or n_ecoles < 1:
        raise ValueError("Il faut au moins une école et un nombre d'élèves positif")
    for nom, v in (("correlation_eleves", correlation_eleves),
                   ("correlation_ecoles", correlation_ecoles)):
        if not 0.0 <= v <= 1.0:
            raise ValueError(f"{nom} doit être dans [0, 1]")
    if longueur_voeux is not None and longueur_voeux < 0:
        raise ValueError("longueur_voeux doit être positive")

    rng = random.Random(graine)
    eleves = [f"i{k}" for k in range(1, n_eleves + 1)]
    ecoles = [f"s{k}" for k in range(1, n_ecoles + 1)]

    if capacites is None:
        capacites = repartir_capacites(round(ratio_capacite * n_eleves), n_ecoles)
    if len(capacites) != n_ecoles:
        raise ValueError("Il faut une capacité par école")

    popularite = {s: rng.random() for s in ecoles}
    note = {i: rng.random() for i in eleves}

    voeux = {}
    for i in eleves:
        liste = _classement(ecoles, popularite, correlation_eleves, rng)
        voeux[i] = liste if longueur_voeux is None else liste[:longueur_voeux]
    priorites = {s: _classement(eleves, note, correlation_ecoles, rng) for s in ecoles}

    return Instance(eleves, ecoles, dict(zip(ecoles, capacites)), voeux, priorites)


def exemple_cours() -> Instance:
    """Exemple du cours (« Algorithmes d'affectation ») : 3 élèves, 3 écoles, q = 1."""
    return Instance(
        eleves=["i1", "i2", "i3"],
        ecoles=["s1", "s2", "s3"],
        capacites={"s1": 1, "s2": 1, "s3": 1},
        voeux={"i1": ["s2", "s1", "s3"], "i2": ["s1", "s2", "s3"], "i3": ["s1", "s2", "s3"]},
        priorites={"s1": ["i1", "i3", "i2"], "s2": ["i2", "i1", "i3"], "s3": ["i2", "i1", "i3"]},
    )
