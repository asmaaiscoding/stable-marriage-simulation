"""Plan d'expériences : génération des jeux de données, exécution des
algorithmes, mesure de la satisfaction, export CSV et figures.

Chaque configuration est répétée R fois (graines 0, 1, ..., R-1) : les
résultats sont donc exactement reproductibles (hors temps d'exécution).

Expériences :
  E1 correlation  : influence de la corrélation des préférences (α = β) ;
  E2 capacite     : influence du rapport offre / demande (Σ q_s / n) ;
  E3 taille       : passage à l'échelle (n de 10 à 2000) ;
  E4 mariage      : cas « un pour un » (q_s = 1, n = m), comparaison à la théorie ;
  E5 troncature   : listes de vœux limitées à k écoles ;
  + distribution des rangs obtenus (configuration de référence).
"""

from __future__ import annotations

import csv
import math
import statistics
import time
from collections import defaultdict
from pathlib import Path
from typing import Callable, Iterable

from .acceptation_differee import Resultat, acceptation_differee
from .boston import boston
from .generation import generer_instance
from .modele import Instance
from .satisfaction import (comparer_leximin, rang_eleve, resume_satisfaction,
                           satisfactions_ecoles, satisfactions_eleves)
from .verification import echanges_avantageux, erreurs_realisabilite, paires_bloquantes

ALGORITHMES: dict[str, Callable[[Instance], Resultat]] = {
    "AD-élèves": lambda inst: acceptation_differee(inst, "eleves"),
    "AD-écoles": lambda inst: acceptation_differee(inst, "ecoles"),
    "Boston": boston,
}
COULEURS = {"AD-élèves": "tab:blue", "AD-écoles": "tab:orange", "Boston": "tab:green"}
REFERENCE = dict(n_eleves=200, n_ecoles=20, ratio_capacite=1.0,
                 correlation_eleves=0.5, correlation_ecoles=0.5)


# ---------------------------------------------------------------------- #
# Exécution d'une configuration
# ---------------------------------------------------------------------- #
def evaluer_instance(inst: Instance) -> list[dict]:
    """Exécute les trois algorithmes sur une instance et renvoie une ligne par algorithme."""
    lignes, sat, affectations = [], {}, {}
    for nom, algo in ALGORITHMES.items():
        debut = time.perf_counter()
        res = algo(inst)
        duree = time.perf_counter() - debut
        aff = affectations[nom] = res.affectation
        if erreurs_realisabilite(inst, aff):
            raise AssertionError(f"{nom} a produit une affectation non réalisable")
        bloquantes = paires_bloquantes(inst, aff)
        if nom.startswith("AD") and bloquantes:
            raise AssertionError(f"{nom} a produit une affectation instable")
        sat[nom] = (list(satisfactions_eleves(inst, aff).values()),
                    list(satisfactions_ecoles(inst, aff).values()))
        ligne = {"algorithme": nom, "nb_propositions": res.nb_propositions,
                 "nb_etapes": res.nb_etapes, "temps_ms": 1000 * duree,
                 "nb_envies_justifiees": sum(p.type == "envie justifiée" for p in bloquantes),
                 "nb_gaspillages": sum(p.type == "gaspillage" for p in bloquantes),
                 "nb_echanges_avantageux": len(echanges_avantageux(inst, aff))}
        ligne.update(resume_satisfaction(inst, aff))
        lignes.append(ligne)
    # Comparaison leximin de chaque algorithme avec AD-élèves (+1 : meilleur, -1 : moins bon).
    # « identique_ADE » : même affectation que AD-élèves. Pour AD-écoles, c'est
    # le signe que l'affectation stable est UNIQUE (les deux extrêmes du treillis
    # des affectations stables coïncident).
    for ligne in lignes:
        nom = ligne["algorithme"]
        ligne["leximin_eleves_vs_ADE"] = comparer_leximin(sat[nom][0], sat["AD-élèves"][0])
        ligne["leximin_ecoles_vs_ADE"] = comparer_leximin(sat[nom][1], sat["AD-élèves"][1])
        ligne["identique_ADE"] = float(affectations[nom] == affectations["AD-élèves"])
    return lignes


def executer_plan(experience: str, parametre: str, valeurs: Iterable,
                  fabrique: Callable[[object, int], Instance], repetitions: int) -> list[dict]:
    lignes = []
    for v in valeurs:
        for graine in range(repetitions):
            inst = fabrique(v, graine)
            for ligne in evaluer_instance(inst):
                lignes.append({"experience": experience, "parametre": parametre, "valeur": v,
                               "graine": graine, "n": inst.n, "m": inst.m, **ligne})
    return lignes


def plans(rapide: bool) -> list[tuple]:
    """Définition des cinq expériences : (nom, paramètre, valeurs, fabrique d'instances)."""
    ref = REFERENCE

    def avec(**changements):
        return {**ref, **changements}

    tailles = [10, 50, 100, 200] if rapide else [10, 20, 50, 100, 200, 500, 1000, 2000]
    tailles_11 = [5, 10, 20, 50] if rapide else [5, 10, 20, 50, 100, 200, 500]
    return [
        ("E1_correlation", "alpha", [0.0, 0.25, 0.5, 0.75, 1.0],
         lambda a, g: generer_instance(**avec(correlation_eleves=a, correlation_ecoles=a),
                                       graine=g)),
        ("E2_capacite", "ratio", [0.6, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 2.0],
         lambda r, g: generer_instance(**avec(ratio_capacite=r), graine=g)),
        ("E3_taille", "n", tailles,
         lambda n, g: generer_instance(**avec(n_eleves=n, n_ecoles=max(1, n // 10)), graine=g)),
        ("E4_mariage", "n", tailles_11,
         lambda n, g: generer_instance(n, n, ratio_capacite=1.0, graine=g)),
        ("E5_troncature", "k", [1, 2, 3, 5, 10, 20],
         lambda k, g: generer_instance(**avec(), longueur_voeux=k, graine=g)),
    ]


# ---------------------------------------------------------------------- #
# Agrégation et export
# ---------------------------------------------------------------------- #
INDICATEURS = [
    "eleves_satisfaction_moyenne", "eleves_satisfaction_min", "eleves_gini",
    "eleves_rang_moyen", "eleves_rang_pire", "eleves_pct_voeu1", "eleves_pct_top3",
    "eleves_pct_non_affectes", "ecoles_satisfaction_moyenne", "ecoles_satisfaction_min",
    "ecoles_gini", "ecoles_rang_moyen_admis", "ecoles_taux_remplissage",
    "ecart_eleves_moins_ecoles", "nb_propositions", "nb_etapes", "temps_ms",
    "nb_envies_justifiees", "nb_gaspillages", "nb_echanges_avantageux",
    "leximin_eleves_vs_ADE", "leximin_ecoles_vs_ADE", "identique_ADE",
]


def agreger(lignes: list[dict]) -> list[dict]:
    """Moyenne et écart-type de chaque indicateur par (expérience, valeur, algorithme)."""
    groupes: dict[tuple, list[dict]] = defaultdict(list)
    for l in lignes:
        groupes[(l["experience"], l["parametre"], l["valeur"], l["algorithme"])].append(l)
    resume = []
    for (exp, param, val, algo), groupe in groupes.items():
        ligne = {"experience": exp, "parametre": param, "valeur": val, "algorithme": algo,
                 "repetitions": len(groupe), "n": groupe[0]["n"], "m": groupe[0]["m"]}
        for ind in INDICATEURS:
            xs = [g[ind] for g in groupe if ind in g and not _est_nan(g[ind])]
            ligne[f"{ind}_moy"] = statistics.fmean(xs) if xs else float("nan")
            ligne[f"{ind}_et"] = statistics.pstdev(xs) if len(xs) > 1 else 0.0
        resume.append(ligne)
    return resume


def _est_nan(x) -> bool:
    return isinstance(x, float) and math.isnan(x)


def ecrire_csv(chemin: Path, lignes: list[dict]) -> None:
    colonnes: list[str] = []
    for l in lignes:
        colonnes.extend(c for c in l if c not in colonnes)
    with chemin.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=colonnes, delimiter=";")
        w.writeheader()
        for l in lignes:
            w.writerow({c: (f"{v:.6g}" if isinstance(v, float) else v) for c, v in l.items()})


def distribution_reference(repetitions: int) -> dict[str, dict]:
    """Proportion moyenne d'élèves obtenant leur vœu de rang r (configuration de référence)."""
    comptes: dict[str, dict] = {nom: defaultdict(int) for nom in ALGORITHMES}
    total = 0
    for graine in range(repetitions):
        inst = generer_instance(**REFERENCE, graine=graine)
        total += inst.n
        for nom, algo in ALGORITHMES.items():
            aff = algo(inst).affectation
            for i in inst.eleves:
                comptes[nom][rang_eleve(inst, aff, i)] += 1
    return {nom: {r: 100 * c / total for r, c in d.items()} for nom, d in comptes.items()}


# ---------------------------------------------------------------------- #
# Figures
# ---------------------------------------------------------------------- #
def _serie(resume, exp, algo, ind):
    pts = sorted((l["valeur"], l[f"{ind}_moy"], l[f"{ind}_et"]) for l in resume
                 if l["experience"] == exp and l["algorithme"] == algo)
    return [p[0] for p in pts], [p[1] for p in pts], [p[2] for p in pts]


def _courbes(ax, resume, exp, ind, algos=ALGORITHMES, **style):
    for algo in algos:
        x, y, e = _serie(resume, exp, algo, ind)
        ax.errorbar(x, y, yerr=e, marker="o", ms=4, capsize=3, label=algo,
                    color=COULEURS[algo], **style)


def tracer_figures(resume: list[dict], distribution: dict, dossier: Path) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.3})
    fichiers: list[Path] = []

    def sauver(fig, nom):
        fig.tight_layout()
        for ext in ("png", "pdf"):
            chemin = dossier / f"{nom}.{ext}"
            fig.savefig(chemin, dpi=200)
            fichiers.append(chemin)
        plt.close(fig)

    # F1 — satisfaction en fonction de la corrélation
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    for ax, cote, titre in zip(axes, ("eleves", "ecoles"), ("Élèves", "Établissements")):
        _courbes(ax, resume, "E1_correlation", f"{cote}_satisfaction_moyenne")
        ax.set(title=titre, xlabel="corrélation des préférences α = β")
    axes[0].set_ylabel("satisfaction moyenne")
    axes[0].legend()
    sauver(fig, "f1_correlation_satisfaction")

    # F2 — instabilité de Boston et coût en efficacité de la stabilité
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    _courbes(axes[0], resume, "E1_correlation", "nb_envies_justifiees", algos=["Boston"])
    axes[0].set(title="Envies justifiées (Boston)", xlabel="α = β", ylabel="nombre moyen")
    _courbes(axes[1], resume, "E1_correlation", "nb_echanges_avantageux")
    axes[1].set(title="Échanges mutuellement avantageux", xlabel="α = β", ylabel="nombre moyen")
    axes[1].legend()
    sauver(fig, "f2_stabilite_efficacite")

    # F3 — rapport offre / demande
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
    for ax, ind, titre in zip(axes, ("eleves_satisfaction_moyenne", "ecoles_satisfaction_moyenne",
                                     "eleves_pct_non_affectes"),
                              ("Satisfaction des élèves", "Satisfaction des établissements",
                               "Élèves non affectés (%)")):
        _courbes(ax, resume, "E2_capacite", ind)
        ax.set(title=titre, xlabel="places / élèves")
    axes[0].legend()
    sauver(fig, "f3_capacite")

    # F4 — passage à l'échelle
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for ax, ind, titre in zip(axes, ("nb_propositions", "temps_ms"),
                              ("Nombre de propositions", "Temps d'exécution (ms)")):
        _courbes(ax, resume, "E3_taille", ind)
        ax.set(title=titre, xlabel="nombre d'élèves n (m = n/10)", xscale="log", yscale="log")
    x, _, _ = _serie(resume, "E3_taille", "AD-élèves", "nb_propositions")
    axes[0].plot(x, [v * max(1, v // 10) for v in x], "k--", lw=1, label="n·m (borne)")
    axes[0].legend()
    sauver(fig, "f4_taille")

    # F5 — mariage un pour un : comparaison avec les ordres de grandeur théoriques
    fig, ax = plt.subplots(figsize=(5.6, 3.8))
    for algo, cote, style in (("AD-élèves", "eleves", "o-"), ("AD-élèves", "ecoles", "s-")):
        x, y, e = _serie(resume, "E4_mariage", algo, f"{cote}_rang_moyen"
                         if cote == "eleves" else "ecoles_rang_moyen_admis")
        ax.errorbar(x, y, yerr=e, fmt=style, ms=4, capsize=3,
                    label=("rang moyen côté proposant (élèves)" if cote == "eleves"
                           else "rang moyen côté receveur (écoles)"))
    xs = sorted(x)
    ax.plot(xs, [math.log(v) for v in xs], "k--", lw=1, label="ln n")
    ax.plot(xs, [v / math.log(v) for v in xs], "k:", lw=1, label="n / ln n")
    ax.set(xscale="log", yscale="log", xlabel="n = m (capacités unitaires)",
           ylabel="rang moyen obtenu", title="Mariage stable 1-1, préférences uniformes")
    ax.legend(fontsize=8)
    sauver(fig, "f5_mariage_theorie")

    # F6 — listes tronquées
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for ax, ind, titre in zip(axes, ("eleves_pct_non_affectes", "eleves_satisfaction_moyenne"),
                              ("Élèves non affectés (%)", "Satisfaction moyenne des élèves")):
        _courbes(ax, resume, "E5_troncature", ind)
        ax.set(title=titre, xlabel="nombre maximal de vœux k", xscale="log")
        ax.set_xticks([1, 2, 3, 5, 10, 20], labels=["1", "2", "3", "5", "10", "20"])
    axes[0].legend()
    sauver(fig, "f6_troncature")

    # F7 — distribution des rangs obtenus
    fig, ax = plt.subplots(figsize=(7, 3.4))
    rangs_max = 10
    largeur = 0.27
    for k, (algo, d) in enumerate(distribution.items()):
        xs = list(range(1, rangs_max + 1))
        ys = [d.get(r, 0.0) for r in xs]
        ys.append(sum(v for r, v in d.items() if r is not None and r > rangs_max))
        xs.append(rangs_max + 1)
        ax.bar([x + (k - 1) * largeur for x in xs], ys, width=largeur, label=algo,
               color=COULEURS[algo])
    ax.set_xticks(range(1, rangs_max + 2),
                  labels=[str(r) for r in range(1, rangs_max + 1)] + [f">{rangs_max}"])
    ax.set(xlabel="rang du vœu obtenu", ylabel="% des élèves",
           title="Distribution des rangs (n = 200, m = 20, α = β = 0,5)")
    ax.legend()
    sauver(fig, "f7_distribution_rangs")

    # F8 — influence du côté proposant : unicité de l'affectation stable
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
    for ax, exp, xlabel in ((axes[0], "E1_correlation", "corrélation α = β"),
                            (axes[1], "E2_capacite", "places / élèves")):
        x, y, _ = _serie(resume, exp, "AD-écoles", "identique_ADE")
        ax.plot(x, [100 * v for v in y], "o-", color="tab:purple")
        ax.set(xlabel=xlabel, ylim=(-5, 105))
    axes[0].set_ylabel("% d'instances où\nAD-élèves = AD-écoles")
    fig.suptitle("Unicité de l'affectation stable (AD-élèves = AD-écoles)", fontsize=10)
    sauver(fig, "f8_unicite")
    return fichiers


# ---------------------------------------------------------------------- #
# Point d'entrée
# ---------------------------------------------------------------------- #
def lancer_experiences(dossier: Path, repetitions: int = 30, rapide: bool = False,
                       figures: bool = True, verbeux: bool = True) -> list[dict]:
    dossier.mkdir(parents=True, exist_ok=True)
    lignes = []
    for nom, param, valeurs, fabrique in plans(rapide):
        debut = time.perf_counter()
        lignes += executer_plan(nom, param, valeurs, fabrique, repetitions)
        if verbeux:
            print(f"  {nom:<16} terminé en {time.perf_counter() - debut:5.1f} s")
    resume = agreger(lignes)
    ecrire_csv(dossier / "resultats_bruts.csv", lignes)
    ecrire_csv(dossier / "resultats_resume.csv", resume)
    distribution = distribution_reference(repetitions)
    ecrire_csv(dossier / "distribution_rangs.csv",
               [{"algorithme": a, "rang": "non affecté" if r is None else r, "pourcentage": p}
                for a, d in distribution.items()
                for r, p in sorted(d.items(), key=lambda t: (t[0] is None, t[0] or 0))])
    if figures:
        dossier_fig = dossier / "figures"
        dossier_fig.mkdir(exist_ok=True)
        tracer_figures(resume, distribution, dossier_fig)
    if verbeux:
        print(f"Résultats écrits dans {dossier.resolve()}")
    return resume
