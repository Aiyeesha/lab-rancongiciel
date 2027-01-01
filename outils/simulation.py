#!/usr/bin/env python3
"""Imite l'EFFET d'un rançongiciel sur les documents fictifs du lab.

Ce n'est pas un rançongiciel : rien n'est chiffré, rien ne se propage, aucune
connexion n'est ouverte. Le contenu est remplacé par des octets aléatoires et
le fichier est renommé. Trois garde-fous :
- le dossier doit contenir le marqueur créé par donnees_test.py ;
- seuls les fichiers du manifeste, encore identiques, sont touchés ;
- les liens symboliques et les chemins hors du dossier sont refusés.
"""
import argparse
import json
import os
import time
from pathlib import Path

from donnees_test import MARQUEUR, TEMOIN, empreinte

SUFFIXE = ".verrouille"
MAXIMUM = 500


def simuler(dossier: Path, manifeste: Path, pause: float = 0.05) -> int:
    if not (dossier / MARQUEUR).is_file():
        raise SystemExit(f"Refusé : {dossier} n'est pas un dossier de test du lab.")
    racine = dossier.resolve()
    touches = 0
    liste = json.loads(manifeste.read_text(encoding="utf-8")).items()
    # Le témoin en dernier : la détection ne doit pas compter sur la chance.
    for nom, attendu in sorted(liste, key=lambda x: (x[0] == TEMOIN, x[0]))[:MAXIMUM]:
        chemin = dossier / nom
        if chemin.is_symlink() or not chemin.is_file() or racine not in chemin.resolve().parents:
            continue
        if empreinte(chemin) != attendu:
            continue
        chemin.write_bytes(os.urandom(chemin.stat().st_size))
        chemin.rename(chemin.with_name(chemin.name + SUFFIXE))
        touches += 1
        time.sleep(pause)
    (dossier / "LISEZ-MOI-SIMULATION.txt").write_text(
        "SIMULATION de rançongiciel (lab). Aucune rançon, aucun chiffrement réel.\n", encoding="utf-8")
    return touches


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--dossier", type=Path, required=True)
    a.add_argument("--manifeste", type=Path, required=True)
    a.add_argument("--pause", type=float, default=0.05)
    o = a.parse_args()
    print(f"{simuler(o.dossier, o.manifeste, o.pause)} fichiers rendus illisibles (simulation).")
