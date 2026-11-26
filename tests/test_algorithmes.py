"""Tests de l'algorithme d'acceptation différée et de Boston.

Lancement (depuis le dossier projet_mariage_stable) :  python -m unittest -v
"""

import itertools
import random
import unittest

from mariage_stable import acceptation_differee, boston, exemple_cours, generer_instance
from mariage_stable.modele import Instance
from mariage_stable.verification import (echanges_avantageux, erreurs_realisabilite,
                                         est_stable, paires_bloquantes)


def instances_aleatoires(nombre, graine=0, n_max=30, m_max=6):
    """Instances variées : tailles, capacités, corrélations et listes tronquées."""
    rng = random.Random(graine)
    for k in range(nombre):
        n, m = rng.randint(0, n_max), rng.randint(1, m_max)
        yield generer_instance(
            n, m,
            ratio_capacite=rng.choice([0.5, 0.8, 1.0, 1.2, 2.0]),
            correlation_eleves=rng.random(), correlation_ecoles=rng.random(),
            longueur_voeux=rng.choice([None, 1, 2, max(1, m // 2)]),
            graine=k)


def affectations_realisables(inst):
    """Énumère toutes les affectations réalisables (petites instances uniquement)."""
    choix = [[None] + [s for s in inst.voeux[i] if i in inst.rang_priorite[s]]
             for i in inst.eleves]
    for combinaison in itertools.product(*choix):
        aff = dict(zip(inst.eleves, combinaison))
        if not erreurs_realisabilite(inst, aff):
            yield aff


def petite_instance_aleatoire(rng):
    """Petite instance avec capacités aléatoires et listes tronquées des deux côtés."""
    n, m = rng.randint(1, 5), rng.randint(1, 3)
    eleves = [f"i{k}" for k in range(1, n + 1)]
    ecoles = [f"s{k}" for k in range(1, m + 1)]
    voeux = {i: rng.sample(ecoles, rng.randint(0, m)) for i in eleves}
    priorites = {s: rng.sample(eleves, rng.randint(0, n)) for s in ecoles}
    capacites = {s: rng.randint(0, 2) for s in ecoles}
    return Instance(eleves, ecoles, capacites, voeux, priorites)


class TestExempleDuCours(unittest.TestCase):
    def setUp(self):
        self.inst = exemple_cours()

    def test_acceptation_differee_eleves(self):
        res = acceptation_differee(self.inst, "eleves")
        self.assertEqual(res.affectation, {"i1": "s1", "i2": "s2", "i3": "s3"})
        self.assertTrue(est_stable(self.inst, res.affectation))

    def test_acceptation_differee_ecoles(self):
        res = acceptation_differee(self.inst, "ecoles")
        self.assertEqual(res.affectation, {"i1": "s1", "i2": "s2", "i3": "s3"})

    def test_boston_et_envie_justifiee(self):
        res = boston(self.inst)
        self.assertEqual(res.affectation, {"i1": "s2", "i2": "s3", "i3": "s1"})
        bloquantes = paires_bloquantes(self.inst, res.affectation)
        self.assertEqual([(p.eleve, p.ecole, p.type) for p in bloquantes],
                         [("i2", "s2", "envie justifiée")])

    def test_boston_manipulable(self):
        # Cours : i2 a intérêt à classer s2 en premier vœu.
        voeux = dict(self.inst.voeux, i2=["s2", "s1", "s3"])
        menteur = Instance(self.inst.eleves, self.inst.ecoles, self.inst.capacites,
                           voeux, self.inst.priorites)
        self.assertEqual(boston(menteur).affectation["i2"], "s2")

    def test_cout_en_efficacite(self):
        # Cours : i1 et i2 gagneraient à échanger leurs places.
        res = acceptation_differee(self.inst, "eleves")
        self.assertEqual(echanges_avantageux(self.inst, res.affectation), [("i1", "i2")])


class TestStabilite(unittest.TestCase):
    def test_stable_sur_instances_aleatoires(self):
        for inst in instances_aleatoires(300):
            for proposant in ("eleves", "ecoles"):
                aff = acceptation_differee(inst, proposant).affectation
                self.assertEqual(erreurs_realisabilite(inst, aff), [])
                self.assertEqual(paires_bloquantes(inst, aff), [], msg=proposant)

    def test_listes_tronquees_des_deux_cotes(self):
        rng = random.Random(1)
        for _ in range(300):
            inst = petite_instance_aleatoire(rng)
            for proposant in ("eleves", "ecoles"):
                self.assertTrue(est_stable(inst, acceptation_differee(inst, proposant).affectation))

    def test_borne_sur_le_nombre_de_propositions(self):
        # Chaque élève postule au plus une fois à chaque école de sa liste.
        for inst in instances_aleatoires(100, graine=7):
            res = acceptation_differee(inst, "eleves")
            self.assertLessEqual(res.nb_propositions, sum(len(l) for l in inst.voeux.values()))


class TestForceBrute(unittest.TestCase):
    """Comparaison avec l'énumération exhaustive des affectations stables."""

    def test_optimalite_et_hopitaux_ruraux(self):
        rng = random.Random(2026)
        for _ in range(250):
            inst = petite_instance_aleatoire(rng)
            stables = [a for a in affectations_realisables(inst)
                       if not paires_bloquantes(inst, a)]
            ad_e = acceptation_differee(inst, "eleves").affectation
            ad_s = acceptation_differee(inst, "ecoles").affectation
            self.assertIn(ad_e, stables)
            self.assertIn(ad_s, stables)
            for a in stables:
                for i in inst.eleves:
                    # AD-élèves : chaque élève est au moins aussi bien que dans
                    # toute affectation stable (optimalité pour les élèves).
                    self.assertFalse(inst.eleve_prefere(i, a[i], ad_e[i]) if a[i] else False)
                    # AD-écoles : c'est la pire affectation stable pour les élèves.
                    self.assertFalse(inst.eleve_prefere(i, ad_s[i], a[i]) if ad_s[i] else False)
                # Théorème des « hôpitaux ruraux » : mêmes élèves affectés et
                # même nombre d'admis par école dans toutes les affectations stables.
                self.assertEqual({i for i in a if a[i]}, {i for i in ad_e if ad_e[i]})
                for s in inst.ecoles:
                    self.assertEqual(sum(v == s for v in a.values()),
                                     sum(v == s for v in ad_e.values()))


class TestNonManipulabilite(unittest.TestCase):
    def test_aucun_eleve_ne_gagne_a_mentir(self):
        rng = random.Random(3)
        for k in range(40):
            inst = generer_instance(4, 3, ratio_capacite=rng.choice([0.75, 1.0]),
                                    correlation_eleves=rng.random(), graine=k)
            vraie = acceptation_differee(inst, "eleves").affectation
            for i in inst.eleves:
                for longueur in range(inst.m + 1):
                    for mensonge in itertools.permutations(inst.ecoles, longueur):
                        voeux = dict(inst.voeux, **{i: list(mensonge)})
                        faux = Instance(inst.eleves, inst.ecoles, inst.capacites,
                                        voeux, inst.priorites)
                        obtenu = acceptation_differee(faux, "eleves").affectation[i]
                        # Évalué avec les VRAIES préférences de i.
                        self.assertFalse(obtenu is not None
                                         and inst.eleve_prefere(i, obtenu, vraie[i]))


class TestCasLimites(unittest.TestCase):
    def test_aucun_eleve(self):
        inst = generer_instance(0, 3, graine=0)
        self.assertEqual(acceptation_differee(inst).affectation, {})

    def test_capacite_insuffisante(self):
        inst = generer_instance(20, 4, ratio_capacite=0.5, graine=1)
        aff = acceptation_differee(inst).affectation
        self.assertEqual(sum(s is not None for s in aff.values()), 10)

    def test_capacite_nulle(self):
        inst = generer_instance(5, 2, capacites=[0, 5], graine=2)
        for proposant in ("eleves", "ecoles"):
            aff = acceptation_differee(inst, proposant).affectation
            self.assertTrue(all(s == "s2" for s in aff.values()))

    def test_preferences_identiques(self):
        # Avec des listes maîtresses des deux côtés, l'élève de meilleure note
        # choisit en premier : dictature sérielle, identique quel que soit le côté.
        inst = generer_instance(30, 5, correlation_eleves=1, correlation_ecoles=1, graine=3)
        self.assertEqual(acceptation_differee(inst, "eleves").affectation,
                         acceptation_differee(inst, "ecoles").affectation)
        ordre = inst.priorites["s1"]
        premiere = inst.voeux["i1"][0]
        q = inst.capacites[premiere]
        aff = acceptation_differee(inst).affectation
        self.assertTrue(all(aff[i] == premiere for i in ordre[:q]))

    def test_voeux_vides(self):
        inst = generer_instance(5, 2, longueur_voeux=0, graine=4)
        self.assertTrue(all(s is None for s in acceptation_differee(inst).affectation.values()))


if __name__ == "__main__":
    unittest.main()
