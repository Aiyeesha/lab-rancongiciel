import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "outils"))

from choisir_sauvegarde import choisir  # noqa: E402
from detecteur import Detecteur, entropie  # noqa: E402
from donnees_test import MARQUEUR, TEMOIN, creer, verifier  # noqa: E402
from simulation import SUFFIXE, simuler  # noqa: E402


class Lab(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.partage = Path(tmp.name) / "partage"
        self.manifeste = Path(tmp.name) / "etat" / "manifeste.json"
        creer(self.partage, self.manifeste, 40)

    def test_donnees_conformes_au_manifeste(self):
        self.assertEqual(verifier(self.partage, self.manifeste), [])

    def test_ne_remplit_pas_un_dossier_deja_utilise(self):
        with self.assertRaises(SystemExit):
            creer(self.partage, self.manifeste, 5)

    def test_simulation_refusee_sans_marqueur(self):
        (self.partage / MARQUEUR).unlink()
        with self.assertRaises(SystemExit):
            simuler(self.partage, self.manifeste, 0)
        self.assertEqual(verifier(self.partage, self.manifeste), [])

    def test_simulation_limitee_au_manifeste(self):
        autre = self.partage / "compta" / "personnel.txt"
        autre.write_text("ne fait pas partie du lab", encoding="utf-8")
        modifie = self.partage / "ventes" / "document-001.txt"
        modifie.write_text("modifié par quelqu'un", encoding="utf-8")
        simuler(self.partage, self.manifeste, 0)
        self.assertEqual(autre.read_text(encoding="utf-8"), "ne fait pas partie du lab")
        self.assertEqual(modifie.read_text(encoding="utf-8"), "modifié par quelqu'un")

    def test_simulation_ne_sort_pas_du_dossier(self):
        dehors = self.partage.parent / "dehors.txt"
        dehors.write_text("intact", encoding="utf-8")
        from donnees_test import empreinte
        self.manifeste.write_text(json.dumps({"../dehors.txt": empreinte(dehors)}), encoding="utf-8")
        self.assertEqual(simuler(self.partage, self.manifeste, 0), 0)
        self.assertEqual(dehors.read_text(encoding="utf-8"), "intact")

    def test_detection_par_la_masse(self):
        (self.partage / TEMOIN).unlink()
        d = Detecteur(self.partage, seuil=10, fenetre=30)
        simuler(self.partage, self.manifeste, 0)
        alerte = d.passe(1000.0)
        self.assertEqual(alerte["regle"], "masse")
        self.assertEqual(alerte["fichiers_suspects"], 40)

    def test_detection_par_le_temoin(self):
        d = Detecteur(self.partage)
        (self.partage / TEMOIN).write_text("touché", encoding="utf-8")
        self.assertEqual(d.passe(1000.0)["regle"], "temoin")

    def test_pas_d_alerte_sur_un_travail_normal(self):
        d = Detecteur(self.partage, seuil=10)
        for p in list(self.partage.rglob("document-*.txt"))[:30]:
            p.write_text(p.read_text(encoding="utf-8") + "ligne ajoutée\n", encoding="utf-8")
        for i in range(15):
            (self.partage / f"photo-{i}.jpg").write_bytes(os.urandom(4096))
        self.assertIsNone(d.passe(1000.0))

    def test_quelques_fichiers_etales_ne_suffisent_pas(self):
        d = Detecteur(self.partage, seuil=10, fenetre=30)
        for i in range(12):
            (self.partage / f"cle-{i}.bin").write_bytes(os.urandom(4096))
            self.assertIsNone(d.passe(1000.0 + i * 20))

    def test_entropie(self):
        self.assertLess(entropie(("facture client " * 200).encode()), 5)
        self.assertGreater(entropie(os.urandom(4096)), 7.8)
        self.assertEqual(entropie(b""), 0.0)

    def test_choix_de_la_derniere_sauvegarde_saine(self):
        s = [{"id": "ancienne", "time": "2027-01-01T10:00:00.123456789Z"},
             {"id": "saine", "time": "2027-01-01T12:30:00.5+01:00"},
             {"id": "infectee", "time": "2027-01-01T12:00:01Z"}]
        debut = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc).timestamp()
        self.assertEqual(choisir(s, debut), "saine")
        self.assertIsNone(choisir(s[2:], debut))

    def test_suffixe_de_simulation(self):
        self.assertEqual(simuler(self.partage, self.manifeste, 0), 41)
        self.assertEqual(len(list(self.partage.rglob("*" + SUFFIXE))), 41)


if __name__ == "__main__":
    unittest.main()
