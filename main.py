"""Interface en ligne de commande du projet « Algorithme du mariage stable ».

Exemples :
  python main.py exemple                         # déroulé de l'exemple du cours
  python main.py generer -n 30 -m 5 --alpha 0.5 --graine 1 -o donnees/instance.json
  python main.py resoudre donnees/instance.json --algo ad-eleves --trace
  python main.py experiences                     # toutes les expériences (≈ 1 à 2 min)
  python main.py experiences --rapide            # version courte (quelques secondes)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from mariage_stable import acceptation_differee, boston, exemple_cours, generer_instance
from mariage_stable.modele import Instance, admis_par_ecole
from mariage_stable.satisfaction import (rang_eleve, resume_satisfaction,
                                         satisfactions_ecoles, satisfactions_eleves)
from mariage_stable.verification import echanges_avantageux, paires_bloquantes

ALGOS = {
    "ad-eleves": lambda inst, t: acceptation_differee(inst, "eleves", t),
    "ad-ecoles": lambda inst, t: acceptation_differee(inst, "ecoles", t),
    "boston": lambda inst, t: boston(inst, t),
}

LIBELLES = {
    "eleves_satisfaction_moyenne": "Satisfaction moyenne des élèves",
    "eleves_satisfaction_min": "Satisfaction minimale des élèves",
    "eleves_rang_moyen": "Rang moyen du vœu obtenu",
    "eleves_rang_pire": "Pire rang obtenu",
    "eleves_pct_voeu1": "% d'élèves ayant leur 1er vœu",
    "eleves_pct_non_affectes": "% d'élèves non affectés",
    "eleves_gini": "Indice de Gini (élèves)",
    "ecoles_satisfaction_moyenne": "Satisfaction moyenne des établissements",
    "ecoles_satisfaction_min": "Satisfaction minimale des établissements",
    "ecoles_rang_moyen_admis": "Rang moyen des admis (priorités)",
    "ecoles_taux_remplissage": "Taux de remplissage (%)",
    "ecoles_gini": "Indice de Gini (établissements)",
}


def afficher_resultat(inst: Instance, res, details: bool) -> None:
    print(f"\n=== {res.algorithme} : {res.nb_propositions} propositions, "
          f"{res.nb_etapes} étapes ===")
    if res.journal:
        print("\n".join(res.journal))
    aff = res.affectation
    if details:
        sat_e, sat_s = satisfactions_eleves(inst, aff), satisfactions_ecoles(inst, aff)
        print("\nAffectation (élève -> école, rang du vœu, satisfaction) :")
        for i in inst.eleves:
            r = rang_eleve(inst, aff, i)
            print(f"  {i:>5} -> {aff[i] or 'non affecté':<11} rang {r if r else '-':>3}"
                  f"   S = {sat_e[i]:.3f}")
        print("Établissements (admis par ordre de priorité, satisfaction) :")
        for s, admis in admis_par_ecole(inst, aff).items():
            sat = f"{sat_s[s]:.3f}" if s in sat_s else "-"
            print(f"  {s:>5} (q={inst.capacites[s]}) : [{', '.join(admis)}]   S = {sat}")
    bloquantes = paires_bloquantes(inst, aff)
    print(f"\nStable : {'oui' if not bloquantes else 'NON'}"
          + "".join(f"\n  paire bloquante ({p.eleve}, {p.ecole}) : {p.type}" for p in bloquantes))
    echanges = echanges_avantageux(inst, aff)
    print(f"Échanges mutuellement avantageux entre élèves : {len(echanges)}"
          + (f"  {echanges[:5]}" if echanges else ""))
    resume = resume_satisfaction(inst, aff)
    print("Indicateurs :")
    for cle, libelle in LIBELLES.items():
        if cle in resume:
            print(f"  {libelle:<42} {resume[cle]:8.3f}")


def cmd_exemple(args) -> None:
    inst = exemple_cours()
    print("Exemple du cours « Algorithmes d'affectation » :")
    for i in inst.eleves:
        print(f"  {i} : ({', '.join(inst.voeux[i])})")
    for s in inst.ecoles:
        print(f"  {s} : ({', '.join(inst.priorites[s])})   q = {inst.capacites[s]}")
    for nom in ("ad-eleves", "ad-ecoles", "boston"):
        afficher_resultat(inst, ALGOS[nom](inst, True), details=True)


def cmd_generer(args) -> None:
    inst = generer_instance(args.eleves, args.ecoles, ratio_capacite=args.ratio,
                            correlation_eleves=args.alpha,
                            correlation_ecoles=args.beta if args.beta is not None else args.alpha,
                            longueur_voeux=args.voeux, graine=args.graine)
    if args.sortie:
        Path(args.sortie).parent.mkdir(parents=True, exist_ok=True)
        inst.sauver(args.sortie)
        print(f"Instance écrite dans {args.sortie} ({inst.n} élèves, {inst.m} écoles, "
              f"{sum(inst.capacites.values())} places)")
    else:
        print(json.dumps(inst.vers_dict(), indent=2, ensure_ascii=False))


def cmd_resoudre(args) -> None:
    inst = Instance.charger(args.instance)
    noms = list(ALGOS) if args.algo == "tous" else [args.algo]
    for nom in noms:
        res = ALGOS[nom](inst, args.trace)
        afficher_resultat(inst, res, details=not args.resume)
        if args.sortie:
            chemin = Path(args.sortie)
            if len(noms) > 1:
                chemin = chemin.with_name(f"{chemin.stem}_{nom}{chemin.suffix}")
            chemin.write_text(json.dumps({
                "algorithme": res.algorithme, "affectation": res.affectation,
                "nb_propositions": res.nb_propositions, "nb_etapes": res.nb_etapes,
                "indicateurs": resume_satisfaction(inst, res.affectation)},
                indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"Résultat écrit dans {chemin}")


def cmd_experiences(args) -> None:
    from mariage_stable.experiences import lancer_experiences
    reps = args.repetitions if args.repetitions else (5 if args.rapide else 30)
    print(f"Lancement des expériences ({reps} répétitions par configuration)...")
    lancer_experiences(Path(args.sortie), reps, args.rapide, figures=not args.sans_figures)


def main(argv=None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # accents corrects dans la console Windows
    p = argparse.ArgumentParser(description="Analyse de l'algorithme du mariage stable")
    sp = p.add_subparsers(dest="commande", required=True)

    sp.add_parser("exemple", help="dérouler l'exemple du cours").set_defaults(f=cmd_exemple)

    g = sp.add_parser("generer", help="générer une instance aléatoire (JSON)")
    g.add_argument("-n", "--eleves", type=int, default=20, help="nombre d'élèves")
    g.add_argument("-m", "--ecoles", type=int, default=4, help="nombre d'établissements")
    g.add_argument("--ratio", type=float, default=1.0, help="nombre de places / nombre d'élèves")
    g.add_argument("--alpha", type=float, default=0.0, help="corrélation des vœux des élèves [0,1]")
    g.add_argument("--beta", type=float, default=None,
                   help="corrélation des priorités des écoles [0,1] (défaut : alpha)")
    g.add_argument("--voeux", type=int, default=None, help="nombre maximal de vœux par élève")
    g.add_argument("--graine", type=int, default=None, help="graine aléatoire")
    g.add_argument("-o", "--sortie", help="fichier JSON de sortie (défaut : affichage)")
    g.set_defaults(f=cmd_generer)

    r = sp.add_parser("resoudre", help="calculer une affectation pour une instance JSON")
    r.add_argument("instance", help="fichier JSON de l'instance")
    r.add_argument("--algo", choices=[*ALGOS, "tous"], default="ad-eleves")
    r.add_argument("--trace", action="store_true", help="afficher le déroulé étape par étape")
    r.add_argument("--resume", action="store_true", help="n'afficher que les indicateurs")
    r.add_argument("-o", "--sortie", help="fichier JSON de résultat")
    r.set_defaults(f=cmd_resoudre)

    e = sp.add_parser("experiences", help="lancer le plan d'expériences complet")
    e.add_argument("--repetitions", type=int, default=None, help="répétitions (défaut 30)")
    e.add_argument("--rapide", action="store_true", help="version courte (5 répétitions)")
    e.add_argument("--sortie", default="resultats", help="dossier de sortie")
    e.add_argument("--sans-figures", action="store_true", help="ne pas tracer les figures")
    e.set_defaults(f=cmd_experiences)

    args = p.parse_args(argv)
    args.f(args)


if __name__ == "__main__":
    main()
