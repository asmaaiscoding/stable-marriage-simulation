"""Modèle de données : une instance du problème d'affectation.

Notations (cohérentes avec le cours « Algorithmes d'affectation ») :
  - élèves  i1, ..., in ;
  - établissements (écoles) s1, ..., sm, de capacités q1, ..., qm ;
  - chaque élève i exprime une liste ordonnée de vœux  i : (s2, s1, s3),
    c'est-à-dire un ordre strict  s2 ≻_i s1 ≻_i s3 ;
  - chaque école s exprime une liste de priorités  s : (i1, i3, i2),
    c'est-à-dire un ordre strict  i1 ≻_s i3 ≻_s i2.

Une liste peut être tronquée : un établissement absent des vœux d'un élève
est inacceptable pour lui (il préfère rester non affecté), et réciproquement.

Une affectation est représentée par un dictionnaire  élève -> école ou None
(None signifie « non affecté »).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

Affectation = dict[str, Optional[str]]


@dataclass
class Instance:
    eleves: list[str]
    ecoles: list[str]
    capacites: dict[str, int]
    voeux: dict[str, list[str]]
    priorites: dict[str, list[str]]
    # Tables de rangs inversés, calculées une fois pour comparer deux
    # candidats en O(1) : rang_voeu[i][s] = position (à partir de 1) de s dans
    # les vœux de i ; rang_priorite[s][i] = position de i dans les priorités de s.
    rang_voeu: dict[str, dict[str, int]] = field(init=False, repr=False)
    rang_priorite: dict[str, dict[str, int]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.valider()
        self.rang_voeu = {
            i: {s: r for r, s in enumerate(self.voeux[i], start=1)} for i in self.eleves
        }
        self.rang_priorite = {
            s: {i: r for r, i in enumerate(self.priorites[s], start=1)} for s in self.ecoles
        }

    # ------------------------------------------------------------------ #
    # Contrôles de cohérence
    # ------------------------------------------------------------------ #
    def valider(self) -> None:
        """Lève ValueError si l'instance est mal formée."""
        if len(set(self.eleves)) != len(self.eleves):
            raise ValueError("Identifiants d'élèves dupliqués")
        if len(set(self.ecoles)) != len(self.ecoles):
            raise ValueError("Identifiants d'écoles dupliqués")
        ens_eleves, ens_ecoles = set(self.eleves), set(self.ecoles)
        if set(self.voeux) != ens_eleves:
            raise ValueError("Chaque élève doit avoir une liste de vœux (éventuellement vide)")
        if set(self.priorites) != ens_ecoles or set(self.capacites) != ens_ecoles:
            raise ValueError("Chaque école doit avoir une capacité et une liste de priorités")
        for s, q in self.capacites.items():
            if not isinstance(q, int) or q < 0:
                raise ValueError(f"Capacité invalide pour {s} : {q}")
        for i, liste in self.voeux.items():
            if len(set(liste)) != len(liste) or not set(liste) <= ens_ecoles:
                raise ValueError(f"Vœux invalides pour {i} : {liste}")
        for s, liste in self.priorites.items():
            if len(set(liste)) != len(liste) or not set(liste) <= ens_eleves:
                raise ValueError(f"Priorités invalides pour {s} : {liste}")

    # ------------------------------------------------------------------ #
    # Accès aux préférences
    # ------------------------------------------------------------------ #
    @property
    def n(self) -> int:
        """Nombre d'élèves."""
        return len(self.eleves)

    @property
    def m(self) -> int:
        """Nombre d'écoles."""
        return len(self.ecoles)

    def acceptable(self, i: str, s: str) -> bool:
        """Vrai si i a classé s ET si s a classé i (couple mutuellement acceptable)."""
        return s in self.rang_voeu[i] and i in self.rang_priorite[s]

    def eleve_prefere(self, i: str, s: str, t: Optional[str]) -> bool:
        """Vrai si l'élève i préfère strictement l'école s à t (t=None : non affecté)."""
        if s not in self.rang_voeu[i]:
            return False
        if t is None:
            return True
        return self.rang_voeu[i][s] < self.rang_voeu[i][t]

    def ecole_prefere(self, s: str, i: str, j: str) -> bool:
        """Vrai si l'école s donne une priorité strictement plus élevée à i qu'à j."""
        return self.rang_priorite[s][i] < self.rang_priorite[s][j]

    # ------------------------------------------------------------------ #
    # Sérialisation JSON
    # ------------------------------------------------------------------ #
    def vers_dict(self) -> dict:
        return {
            "eleves": self.eleves,
            "ecoles": self.ecoles,
            "capacites": self.capacites,
            "voeux": self.voeux,
            "priorites": self.priorites,
        }

    @classmethod
    def depuis_dict(cls, d: dict) -> "Instance":
        return cls(
            eleves=list(d["eleves"]),
            ecoles=list(d["ecoles"]),
            capacites={s: int(q) for s, q in d["capacites"].items()},
            voeux={i: list(l) for i, l in d["voeux"].items()},
            priorites={s: list(l) for s, l in d["priorites"].items()},
        )

    def sauver(self, chemin: "str | Path") -> None:
        Path(chemin).write_text(json.dumps(self.vers_dict(), indent=2, ensure_ascii=False),
                                encoding="utf-8")

    @classmethod
    def charger(cls, chemin: "str | Path") -> "Instance":
        return cls.depuis_dict(json.loads(Path(chemin).read_text(encoding="utf-8")))


def admis_par_ecole(instance: Instance, affectation: Affectation) -> dict[str, list[str]]:
    """Inverse une affectation : école -> liste de ses élèves admis, du plus au moins prioritaire."""
    admis: dict[str, list[str]] = {s: [] for s in instance.ecoles}
    for i, s in affectation.items():
        if s is not None:
            admis[s].append(i)
    for s, liste in admis.items():
        rangs = instance.rang_priorite[s]
        liste.sort(key=lambda i: rangs.get(i, instance.n + 1))
    return admis
