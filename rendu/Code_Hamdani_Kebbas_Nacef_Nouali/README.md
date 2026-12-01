# Algorithme du mariage stable — Projet « Aide à la décision » 2026-2027

Ce projet implémente et analyse l'**algorithme d'acceptation différée** de Gale et Shapley, appliqué à l'affectation d'élèves dans des établissements de capacité limitée. Il couvre les quatre premiers points de l'énoncé :

1. **Génération aléatoire** des vœux des élèves et des priorités des établissements (`generation.py`).
2. **Algorithme du mariage stable**, côté élèves proposants (version du cours) et côté établissements proposants (`acceptation_differee.py`). L'**algorithme de Boston** sert de point de comparaison (`boston.py`).
3. **Mesure de la satisfaction** des élèves et des établissements (`satisfaction.py`), et vérification de la stabilité (`verification.py`).
4. **Tests sur plusieurs jeux de données** : 5 plans d'expériences, 30 répétitions chacun avec des graines fixes (`experiences.py`).

Le point 5 de l'énoncé (extension aux représentations compactes) est traité dans le rapport (section « Extension : représentations compactes des préférences »), sans implémentation, comme le demande l'énoncé.

## Installation

Le projet nécessite Python ≥ 3.10. Le cœur du projet n'utilise que la bibliothèque standard ; seul le tracé des figures a besoin de matplotlib.

```bash
cd projet_mariage_stable
pip install -r requirements.txt
```

## Utilisation

Toutes les commandes se lancent depuis le dossier `projet_mariage_stable`.

| Commande | Effet |
|---|---|
| `python main.py exemple` | Déroule pas à pas l'exemple du cours (3 élèves, 3 écoles) avec les deux variantes de l'acceptation différée et avec Boston. |
| `python main.py generer -n 30 -m 5 --alpha 0.5 --graine 1 -o donnees/inst.json` | Génère une instance aléatoire et l'enregistre en JSON. |
| `python main.py resoudre donnees/inst.json --algo ad-eleves --trace` | Calcule l'affectation, affiche le déroulé, la stabilité et les indicateurs de satisfaction. |
| `python main.py resoudre donnees/inst.json --algo tous --resume` | Compare les trois algorithmes sur la même instance. |
| `python main.py experiences` | Lance toutes les expériences (environ 6 minutes, dont la moitié pour n = 2000) et écrit les CSV et les figures dans `resultats/`. |
| `python main.py experiences --rapide` | Version courte de la même chose (5 répétitions, petites tailles). |
| `python -m unittest -v` | Lance les tests unitaires (25 tests, environ 1 s). |

Options de `generer` :

| Option | Rôle |
|---|---|
| `-n` | nombre d'élèves |
| `-m` | nombre d'établissements |
| `--ratio` | nombre de places divisé par le nombre d'élèves |
| `--alpha` | corrélation des vœux des élèves, dans [0, 1] |
| `--beta` | corrélation des priorités des écoles, dans [0, 1] ; vaut `--alpha` par défaut |
| `--voeux k` | listes de vœux tronquées à k écoles |
| `--graine` | graine aléatoire, pour la reproductibilité |

Pour `resoudre`, l'option `--algo` accepte `ad-eleves`, `ad-ecoles`, `boston` ou `tous`.

## Format des données

Une instance est un fichier JSON. Exemple : [donnees/exemple_cours.json](donnees/exemple_cours.json).

```json
{
  "eleves":    ["i1", "i2", "i3"],
  "ecoles":    ["s1", "s2", "s3"],
  "capacites": {"s1": 1, "s2": 1, "s3": 1},
  "voeux":     {"i1": ["s2", "s1", "s3"], "i2": ["s1", "s2", "s3"], "i3": ["s1", "s2", "s3"]},
  "priorites": {"s1": ["i1", "i3", "i2"], "s2": ["i2", "i1", "i3"], "s3": ["i2", "i1", "i3"]}
}
```

Les listes sont ordonnées du plus préféré au moins préféré : ce sont des ordres stricts. Une liste peut être tronquée. Une école absente des vœux d'un élève est **inacceptable** pour lui, et un élève absent des priorités d'une école est inacceptable pour elle.

## Structure du code

```
Code_Hamdani_Kebbas_Nacef_Nouali/
├── main.py                       interface en ligne de commande
├── README.md                     ce fichier
├── requirements.txt              dépendances (matplotlib)
├── mariage_stable/
│   ├── __init__.py
│   ├── modele.py                 classe Instance (+ validation, JSON, rangs inversés)
│   ├── generation.py             générateur « popularité + bruit » et exemple du cours
│   ├── acceptation_differee.py   Gale-Shapley : élèves ou écoles proposants
│   ├── boston.py                 algorithme de Boston (comparaison)
│   ├── verification.py           réalisabilité, paires bloquantes, échanges avantageux
│   ├── satisfaction.py           mesures individuelles et agrégées
│   └── experiences.py            plan d'expériences, CSV, figures
├── tests/
│   ├── __init__.py
│   ├── test_algorithmes.py       tests des algorithmes (stabilité, force brute, manipulation)
│   └── test_mesures.py           tests du générateur, du modèle et de la satisfaction
├── donnees/
│   ├── exemple_cours.json        exemple du cours (3 élèves, 3 écoles)
│   └── instance_demo.json        petite instance de démonstration (12 élèves, 3 écoles)
└── resultats/                    sorties de « python main.py experiences »
    ├── resultats_bruts.csv
    ├── resultats_resume.csv
    ├── distribution_rangs.csv
    └── figures/
        ├── f1_correlation_satisfaction.pdf
        ├── f2_stabilite_efficacite.pdf
        ├── f3_capacite.pdf
        ├── f4_taille.pdf
        ├── f5_mariage_theorie.pdf
        ├── f6_troncature.pdf
        ├── f7_distribution_rangs.pdf
        └── f8_unicite.pdf
```

## Mesures de satisfaction (résumé)

On utilise une formule unique pour un agent de capacité q, qui a L partenaires possibles et obtient des partenaires de rangs r₁ < r₂ < … dans sa liste. Une place vide compte comme le rang L + 1.

S = (1/q) Σₖ [1 − (rₖ − k) / (L + 1 − k)]

- **Élève** (q = 1, L = m) : S = 1 − (r − 1)/m. Le 1er vœu donne 1, le dernier vœu 1/m, et S = 0 si l'élève n'est pas affecté.
- **Établissement** (L = n) : S = 1 s'il obtient exactement ses q élèves les plus prioritaires, et S = 0 s'il reste vide.

Ces scores sont ensuite agrégés avec les opérateurs vus en cours : moyenne (utilitariste), minimum (égalitariste), comparaison leximin (GMAX) et indice de Gini (équité). Les sorties indiquent aussi le rang moyen, le pire rang, le pourcentage de 1ers vœux et de non-affectés, ainsi que le taux de remplissage.

## Reproductibilité

- Chaque configuration est répétée 30 fois avec les graines `0, 1, …, 29`.
- Les tirages utilisent un générateur `random.Random(graine)` local. La même commande produit donc exactement les mêmes instances et les mêmes résultats, à l'exception des temps d'exécution, qui dépendent de la machine.
- Les sorties se trouvent dans `resultats/` :
  - `resultats_bruts.csv` : une ligne par (expérience, valeur, graine, algorithme) ;
  - `resultats_resume.csv` : moyenne et écart-type de chaque indicateur ;
  - `distribution_rangs.csv` ;
  - `figures/` : les figures `f1` à `f8`, en PNG et en PDF.
- Les CSV utilisent le séparateur `;`, ce qui permet de les ouvrir directement dans Excel en français.

Environnement de développement : Python 3.10.11, matplotlib 3.10.8, Windows.

## Vérifications automatiques

- Chaque affectation produite par l'acceptation différée pendant les expériences est contrôlée : elle doit être réalisable et sans paire bloquante. Sinon, une exception arrête le programme.
- Les tests comparent l'algorithme à une **énumération exhaustive** de toutes les affectations sur 250 petites instances. Ils vérifient la stabilité, l'optimalité pour le côté proposant, le fait que AD-écoles est la pire affectation stable pour les élèves, et le théorème des « hôpitaux ruraux ».
- Ils vérifient aussi la **non-manipulabilité** : aucun élève ne gagne à déclarer une autre liste, et toutes les permutations et troncatures sont essayées.