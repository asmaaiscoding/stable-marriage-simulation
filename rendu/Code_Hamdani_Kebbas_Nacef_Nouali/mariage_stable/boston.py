"""Algorithme de Boston (acceptation immédiate), présenté en cours comme point
de comparaison : il cherche à satisfaire au maximum les premiers choix, mais
n'est ni équitable (envie justifiée possible), ni non manipulable.

Étape k : les élèves non encore affectés postulent à leur k-ième vœu ; chaque
école accepte DÉFINITIVEMENT les meilleurs candidats (selon ses priorités) dans
la limite des places restantes et rejette les autres.
"""

from __future__ import annotations

from collections import defaultdict

from .acceptation_differee import Resultat
from .modele import Affectation, Instance


def boston(inst: Instance, tracer: bool = False) -> Resultat:
    journal: list[str] = []
    affectation: Affectation = {i: None for i in inst.eleves}
    places = dict(inst.capacites)
    nb_propositions = 0
    longueur_max = max((len(l) for l in inst.voeux.values()), default=0)
    etapes_utiles = 0

    for k in range(longueur_max):
        offres: dict[str, list[str]] = defaultdict(list)
        for i in inst.eleves:
            if affectation[i] is None and k < len(inst.voeux[i]):
                offres[inst.voeux[i][k]].append(i)
                nb_propositions += 1
        if not offres:
            break
        etapes_utiles = k + 1
        if tracer:
            journal.append(f"Étape {k + 1} (vœux de rang {k + 1}) : " + "; ".join(
                f"{', '.join(l)} -> {s}" for s, l in sorted(offres.items())))
        for s, candidats in sorted(offres.items()):
            rangs = inst.rang_priorite[s]
            acceptables = sorted((i for i in candidats if i in rangs), key=rangs.__getitem__)
            acceptes = acceptables[:places[s]]
            for i in acceptes:
                affectation[i] = s
            places[s] -= len(acceptes)
            if tracer:
                refuses = [i for i in candidats if i not in acceptes]
                journal.append(f"    {s} accepte définitivement [{', '.join(acceptes)}]"
                               + (f", refuse [{', '.join(refuses)}]" if refuses else ""))

    return Resultat(affectation, "Boston", nb_propositions, etapes_utiles, journal)
