"""Tests du générateur, du modèle et des mesures de satisfaction."""

import tempfile
import unittest
from pathlib import Path

from mariage_stable import acceptation_differee, exemple_cours, generer_instance
from mariage_stable.modele import Instance
from mariage_stable.satisfaction import (comparer_leximin, gini, resume_satisfaction,
                                         satisfactions_ecoles, satisfactions_eleves,
                                         score_rangs)


class TestGeneration(unittest.TestCase):
    def test_reproductibilite(self):
        a = generer_instance(50, 5, correlation_eleves=0.5, graine=42)
        b = generer_instance(50, 5, correlation_eleves=0.5, graine=42)
        c = generer_instance(50, 5, correlation_eleves=0.5, graine=43)
        self.assertEqual(a.vers_dict(), b.vers_dict())
        self.assertNotEqual(a.vers_dict(), c.vers_dict())

    def test_capacites_et_troncature(self):
        inst = generer_instance(23, 4, ratio_capacite=1.2, longueur_voeux=2, graine=1)
        self.assertEqual(sum(inst.capacites.values()), round(1.2 * 23))
        self.assertLessEqual(max(inst.capacites.values()) - min(inst.capacites.values()), 1)
        self.assertTrue(all(len(l) == 2 for l in inst.voeux.values()))
        self.assertTrue(all(len(l) == 23 for l in inst.priorites.values()))

    def test_correlation_totale(self):
        inst = generer_instance(10, 4, correlation_eleves=1, correlation_ecoles=1, graine=5)
        self.assertEqual(len({tuple(l) for l in inst.voeux.values()}), 1)
        self.assertEqual(len({tuple(l) for l in inst.priorites.values()}), 1)

    def test_parametres_invalides(self):
        with self.assertRaises(ValueError):
            generer_instance(5, 2, correlation_eleves=1.5)
        with self.assertRaises(ValueError):
            generer_instance(5, 0)


class TestModele(unittest.TestCase):
    def test_json_aller_retour(self):
        inst = generer_instance(8, 3, longueur_voeux=2, graine=9)
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "instance.json"
            inst.sauver(chemin)
            self.assertEqual(Instance.charger(chemin).vers_dict(), inst.vers_dict())

    def test_instance_invalide(self):
        d = exemple_cours().vers_dict()
        d["voeux"]["i1"] = ["s1", "s1"]
        with self.assertRaises(ValueError):
            Instance.depuis_dict(d)
        d = exemple_cours().vers_dict()
        d["capacites"]["s1"] = -1
        with self.assertRaises(ValueError):
            Instance.depuis_dict(d)


class TestSatisfaction(unittest.TestCase):
    def test_score_eleve(self):
        # m = 4 écoles : 1er vœu -> 1, 2e -> 3/4, dernier -> 1/4, non affecté -> 0.
        self.assertEqual(score_rangs([1], 1, 4), 1.0)
        self.assertEqual(score_rangs([2], 1, 4), 0.75)
        self.assertEqual(score_rangs([4], 1, 4), 0.25)
        self.assertEqual(score_rangs([], 1, 4), 0.0)

    def test_score_ecole(self):
        # n = 10 élèves, q = 3.
        self.assertEqual(score_rangs([1, 2, 3], 3, 10), 1.0)          # idéal
        self.assertEqual(score_rangs([], 3, 10), 0.0)                 # vide
        self.assertAlmostEqual(score_rangs([8, 9, 10], 3, 10), (1 - 7/10 + 1 - 7/9 + 1 - 7/8) / 3)
        self.assertGreater(score_rangs([1, 2, 10], 3, 10), score_rangs([1, 2], 3, 10))
        self.assertIsNone(score_rangs([], 0, 10))                     # capacité nulle

    def test_exemple_du_cours(self):
        inst = exemple_cours()
        aff = acceptation_differee(inst).affectation
        for obtenu, attendu in ((satisfactions_eleves(inst, aff), {"i1": 2/3, "i2": 2/3, "i3": 1/3}),
                                (satisfactions_ecoles(inst, aff), {"s1": 1, "s2": 1, "s3": 1/3})):
            self.assertEqual(obtenu.keys(), attendu.keys())
            for cle in attendu:
                self.assertAlmostEqual(obtenu[cle], attendu[cle])
        resume = resume_satisfaction(inst, aff)
        self.assertAlmostEqual(resume["eleves_rang_moyen"], 7/3)
        self.assertEqual(resume["eleves_pct_non_affectes"], 0.0)

    def test_gini_et_leximin(self):
        self.assertEqual(gini([0.5, 0.5, 0.5]), 0.0)
        self.assertAlmostEqual(gini([0, 0, 0, 1]), 0.75)
        self.assertEqual(comparer_leximin([0.2, 0.9], [0.3, 0.4]), -1)
        self.assertEqual(comparer_leximin([0.9, 0.2], [0.2, 0.9]), 0)


if __name__ == "__main__":
    unittest.main()
