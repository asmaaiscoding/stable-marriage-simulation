"""Vérification des propriétés d'une affectation.

Définitions (cours, « critères normatifs ») :
  - affectation réalisable : chaque élève est affecté au plus à une école qu'il
    a classée et qui l'a classé, et aucune capacité n'est dépassée ;
  - paire bloquante (i, s) : i et s sont mutuellement acceptables, i préfère s
    à son affectation, et s a une place libre ou préfère i à l'un de ses admis.
    * si s est pleine, il s'agit d'une ENVIE JUSTIFIÉE (non-respect des priorités) ;
    * si s a une place libre, il s'agit d'un GASPILLAGE de place.
  - affectation stable : réalisable et sans paire bloquante.
"""

from __future__ import annotations

from dataclasses import dataclass

from .modele import Affectation, Instance, admis_par_ecole


@dataclass
class PaireBloquante:
    eleve: str
    ecole: str
    type: str  # "envie justifiée" ou "gaspillage"


def erreurs_realisabilite(inst: Instance, aff: Affectation) -> list[str]:
    """Liste (vide si tout va bien) des violations de réalisabilité."""
    erreurs = []
    if set(aff) != set(inst.eleves):
        erreurs.append("l'affectation ne couvre pas exactement les élèves de l'instance")
    for i, s in aff.items():
        if s is not None and not inst.acceptable(i, s):
            erreurs.append(f"{i} affecté à {s} alors que le couple n'est pas mutuellement acceptable")
    for s, admis in admis_par_ecole(inst, aff).items():
        if len(admis) > inst.capacites[s]:
            erreurs.append(f"capacité de {s} dépassée ({len(admis)} > {inst.capacites[s]})")
    return erreurs


def paires_bloquantes(inst: Instance, aff: Affectation) -> list[PaireBloquante]:
    """Énumère toutes les paires bloquantes ; complexité O(somme des longueurs des listes)."""
    admis = admis_par_ecole(inst, aff)
    resultat = []
    for i in inst.eleves:
        actuelle = aff[i]
        for s in inst.voeux[i]:
            if s == actuelle:
                break  # les écoles suivantes sont moins bien classées que l'affectation
            if i not in inst.rang_priorite[s]:
                continue
            if len(admis[s]) < inst.capacites[s]:
                resultat.append(PaireBloquante(i, s, "gaspillage"))
            elif admis[s] and inst.ecole_prefere(s, i, admis[s][-1]):
                resultat.append(PaireBloquante(i, s, "envie justifiée"))
    return resultat


def est_stable(inst: Instance, aff: Affectation) -> bool:
    return not erreurs_realisabilite(inst, aff) and not paires_bloquantes(inst, aff)


def echanges_avantageux(inst: Instance, aff: Affectation) -> list[tuple[str, str]]:
    """Paires d'élèves (i, j) qui gagneraient TOUS LES DEUX à échanger leurs places.

    Indicateur du « coût en efficacité » de la stabilité (cf. dernier exemple du
    cours : i1 et i2 gagneraient à échanger, au prix d'une envie justifiée de i3).
    Seuls les échanges bilatéraux sont comptés : c'est une borne inférieure des
    améliorations de Pareto possibles.
    """
    par_ecole = admis_par_ecole(inst, aff)
    paires = []
    ecoles = [s for s in inst.ecoles if par_ecole[s]]
    for a, s in enumerate(ecoles):
        for t in ecoles[a + 1:]:
            # i (en s) veut t, j (en t) veut s, et chacun est acceptable pour l'autre école
            veulent_t = [i for i in par_ecole[s] if inst.eleve_prefere(i, t, s)
                         and i in inst.rang_priorite[t]]
            if not veulent_t:
                continue
            veulent_s = [j for j in par_ecole[t] if inst.eleve_prefere(j, s, t)
                         and j in inst.rang_priorite[s]]
            paires.extend((i, j) for i in veulent_t for j in veulent_s)
    return paires
