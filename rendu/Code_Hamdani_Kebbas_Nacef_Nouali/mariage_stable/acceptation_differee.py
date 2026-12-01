"""Algorithme d'acceptation différée (Gale & Shapley, 1962).

Deux variantes sont fournies :
  - proposant = "eleves"  : les élèves candidatent, les écoles acceptent
    temporairement (version présentée en cours) -> affectation stable
    optimale pour les élèves ;
  - proposant = "ecoles"  : les écoles font des offres, les élèves acceptent
    temporairement -> affectation stable optimale pour les écoles.

L'algorithme est déroulé par étapes (rondes), exactement comme dans le cours :
à l'étape k, tous les candidats rejetés à l'étape k-1 font simultanément une
nouvelle proposition, puis chaque destinataire examine conjointement ses
partenaires temporaires et les nouvelles propositions, garde les meilleurs dans
la limite de sa capacité et rejette les autres. Le résultat ne dépend pas de
l'ordre dans lequel les propositions sont traitées (unicité de l'affectation
stable optimale pour le côté proposant).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Optional

from .modele import Affectation, Instance


@dataclass
class Resultat:
    """Sortie d'un algorithme d'affectation."""

    affectation: Affectation
    algorithme: str
    nb_propositions: int = 0
    nb_etapes: int = 0
    journal: list[str] = field(default_factory=list)


def acceptation_differee(instance: Instance, proposant: str = "eleves",
                         tracer: bool = False) -> Resultat:
    """Calcule l'affectation stable optimale pour le côté proposant."""
    if proposant == "eleves":
        return _eleves_proposent(instance, tracer)
    if proposant == "ecoles":
        return _ecoles_proposent(instance, tracer)
    raise ValueError("proposant doit valoir 'eleves' ou 'ecoles'")


# ---------------------------------------------------------------------- #
# Variante 1 : les élèves proposent (version du cours)
# ---------------------------------------------------------------------- #
def _eleves_proposent(inst: Instance, tracer: bool) -> Resultat:
    journal: list[str] = []
    prochain_voeu = {i: 0 for i in inst.eleves}          # indice du prochain vœu à tenter
    admis_temp: dict[str, list[str]] = {s: [] for s in inst.ecoles}
    candidats = [i for i in inst.eleves if inst.voeux[i]]  # élèves libres ayant encore des vœux
    nb_propositions = etape = 0

    while candidats:
        etape += 1
        # 1) Chaque candidat libre postule à son vœu suivant.
        offres: dict[str, list[str]] = defaultdict(list)
        for i in candidats:
            s = inst.voeux[i][prochain_voeu[i]]
            prochain_voeu[i] += 1
            offres[s].append(i)
            nb_propositions += 1
        if tracer:
            journal.append(f"Étape {etape} : " + "; ".join(
                f"{', '.join(l)} -> {s}" for s, l in sorted(offres.items())))

        # 2) Chaque école examine conjointement ses admis temporaires et les
        #    nouveaux candidats, garde les q meilleurs et rejette les autres.
        rejetes: list[str] = []
        for s, nouveaux in sorted(offres.items()):
            q, rangs = inst.capacites[s], inst.rang_priorite[s]
            acceptables = [i for i in nouveaux if i in rangs]
            rejetes.extend(i for i in nouveaux if i not in rangs)
            examines = sorted(admis_temp[s] + acceptables, key=rangs.__getitem__)
            admis_temp[s], refuses = examines[:q], examines[q:]
            rejetes.extend(refuses)
            if tracer:
                journal.append(f"    {s} (q={q}) garde [{', '.join(admis_temp[s])}]"
                               + (f", rejette [{', '.join(refuses)}]" if refuses else ""))

        # 3) Les rejetés qui ont encore des vœux candidateront à l'étape suivante.
        candidats = [i for i in rejetes if prochain_voeu[i] < len(inst.voeux[i])]

    affectation: Affectation = {i: None for i in inst.eleves}
    for s, liste in admis_temp.items():
        for i in liste:
            affectation[i] = s
    if tracer:
        journal.append("Plus aucun rejet : l'affectation temporaire devient définitive.")
    return Resultat(affectation, "AD-élèves", nb_propositions, etape, journal)


# ---------------------------------------------------------------------- #
# Variante 2 : les écoles proposent
# ---------------------------------------------------------------------- #
def _ecoles_proposent(inst: Instance, tracer: bool) -> Resultat:
    journal: list[str] = []
    prochain = {s: 0 for s in inst.ecoles}               # prochain élève à solliciter
    tenus: dict[str, set[str]] = {s: set() for s in inst.ecoles}  # offres détenues par des élèves
    courant: dict[str, Optional[str]] = {i: None for i in inst.eleves}
    nb_propositions = etape = 0

    def places_a_pourvoir(s: str) -> int:
        """Nombre d'offres que s peut encore émettre à cette étape."""
        libres = inst.capacites[s] - len(tenus[s])
        restants = len(inst.priorites[s]) - prochain[s]
        return max(0, min(libres, restants))

    while any(places_a_pourvoir(s) for s in inst.ecoles):
        etape += 1
        # 1) Chaque école ayant des places libres fait une offre aux élèves
        #    suivants de sa liste (autant que de places libres).
        offres: dict[str, list[str]] = defaultdict(list)    # élève -> écoles qui lui proposent
        for s in inst.ecoles:
            for _ in range(places_a_pourvoir(s)):
                i = inst.priorites[s][prochain[s]]
                prochain[s] += 1
                offres[i].append(s)
                nb_propositions += 1
        if tracer:
            journal.append(f"Étape {etape} : " + "; ".join(
                f"{', '.join(l)} -> {i}" for i, l in sorted(offres.items())))

        # 2) Chaque élève garde la meilleure offre parmi l'offre détenue et les
        #    nouvelles, et rejette les autres (y compris les écoles inacceptables).
        for i, ecoles_offrantes in sorted(offres.items()):
            options = [s for s in ecoles_offrantes if s in inst.rang_voeu[i]]
            if courant[i] is not None:
                options.append(courant[i])
            meilleure = min(options, key=inst.rang_voeu[i].__getitem__, default=None)
            if courant[i] is not None and courant[i] != meilleure:
                tenus[courant[i]].discard(i)                 # l'ancienne école perd l'élève
            if meilleure is not None:
                tenus[meilleure].add(i)
            courant[i] = meilleure
            if tracer:
                refus = [s for s in ecoles_offrantes if s != meilleure]
                journal.append(f"    {i} garde {meilleure}"
                               + (f", rejette [{', '.join(refus)}]" if refus else ""))

    if tracer:
        journal.append("Plus aucune offre possible : l'affectation devient définitive.")
    return Resultat(dict(courant), "AD-écoles", nb_propositions, etape, journal)
