# preparer_rendu.py
# À lancer à la racine du projet : python preparer_rendu.py
# Crée rendu/Code_MariageStable_Hamdani_Kebbas_Nacef_Nouali/ avec uniquement
# les fichiers nécessaires au code source. C'est ce dossier que tu zippes.

import shutil
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
NOM_DOSSIER = "Code_MariageStable_Hamdani_Kebbas_Nacef_Nouali"
DEST = RACINE / "rendu" / NOM_DOSSIER

# Fichiers à la racine
FICHIERS_RACINE = ["main.py", "README.md", "requirements.txt"]

# Dossiers : (dossier, motifs à copier)
DOSSIERS = [
    ("mariage_stable", ["*.py"]),
    ("tests",          ["*.py"]),
    ("donnees",        ["*.json"]),
    ("resultats",      ["*.csv"]),
    ("resultats/figures", ["*.pdf"]),   # PDF seulement, pas de PNG
]

IGNORER = {"__pycache__", ".pytest_cache", ".DS_Store"}


def copier(src: Path, dst: Path, copies: list, manquants: list):
    if not src.exists():
        manquants.append(str(src.relative_to(RACINE)))
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    copies.append(str(dst.relative_to(DEST)))


def main():
    if not (RACINE / "main.py").exists():
        sys.exit("Lance ce script à la racine du projet (là où se trouve main.py).")

    # On repart d'un dossier vide pour ne pas garder d'anciens fichiers
    if DEST.exists():
        shutil.rmtree(DEST)
    DEST.mkdir(parents=True)

    copies, manquants = [], []

    for nom in FICHIERS_RACINE:
        copier(RACINE / nom, DEST / nom, copies, manquants)

    for dossier, motifs in DOSSIERS:
        src_dir = RACINE / dossier
        if not src_dir.is_dir():
            manquants.append(dossier + "/")
            continue
        for motif in motifs:
            trouves = sorted(p for p in src_dir.glob(motif)
                             if p.is_file() and p.name not in IGNORER)
            if not trouves:
                manquants.append(f"{dossier}/{motif}")
            for p in trouves:
                copier(p, DEST / dossier / p.name, copies, manquants)

    # Affichage
    print(f"Dossier créé : {DEST.relative_to(RACINE)}\n")
    for c in copies:
        print("  +", c)
    print(f"\n{len(copies)} fichiers copiés.")
    if manquants:
        print("\nATTENTION, introuvables :")
        for m in manquants:
            print("  -", m)
    else:
        print("Aucun fichier manquant.")
    print(f"\nÀ zipper : {DEST.relative_to(RACINE)}")


if __name__ == "__main__":
    main()