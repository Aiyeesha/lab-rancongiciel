#!/usr/bin/env python3
"""Crée des documents fictifs et leur manifeste (empreintes SHA-256).

Le manifeste est rangé hors du partage : il sert à vérifier la restauration,
et il limite la simulation aux seuls fichiers créés ici.
"""
import argparse
import hashlib
import json
import random
from pathlib import Path

MARQUEUR = ".lab-autorise"
TEMOIN = "_ne_pas_toucher.txt"
MOTS = "client facture livraison contrat réunion projet budget planning commande service".split()


def empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def creer(dossier: Path, manifeste: Path, nombre: int) -> dict:
    dossier.mkdir(parents=True, exist_ok=True)
    if any(p.name != MARQUEUR for p in dossier.iterdir()):
        raise SystemExit(f"{dossier} n'est pas vide : rien n'est créé.")
    (dossier / MARQUEUR).write_text("Dossier de test du lab. Données fictives.\n", encoding="utf-8")
    hasard = random.Random(2027)
    fichiers = {}
    for i in range(1, nombre + 1):
        service = ("compta", "ventes", "rh")[i % 3]
        chemin = dossier / service / f"document-{i:03d}.txt"
        chemin.parent.mkdir(exist_ok=True)
        lignes = [" ".join(hasard.choices(MOTS, k=12)) for _ in range(40)]
        chemin.write_text("DONNÉES FICTIVES\n" + "\n".join(lignes) + "\n", encoding="utf-8")
        fichiers[chemin.relative_to(dossier).as_posix()] = empreinte(chemin)
    temoin = dossier / TEMOIN
    temoin.write_text("Fichier témoin : personne ne doit le modifier.\n" * 20, encoding="utf-8")
    fichiers[TEMOIN] = empreinte(temoin)
    manifeste.parent.mkdir(parents=True, exist_ok=True)
    manifeste.write_text(json.dumps(fichiers, indent=1, sort_keys=True), encoding="utf-8")
    return fichiers


def verifier(dossier: Path, manifeste: Path) -> list[str]:
    """Liste des fichiers absents ou différents du manifeste."""
    attendu = json.loads(manifeste.read_text(encoding="utf-8"))
    return [n for n, h in attendu.items() if not (dossier / n).is_file() or empreinte(dossier / n) != h]


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("action", choices=["creer", "verifier"])
    a.add_argument("--dossier", type=Path, required=True)
    a.add_argument("--manifeste", type=Path, required=True)
    a.add_argument("--nombre", type=int, default=120)
    o = a.parse_args()
    if o.action == "creer":
        print(f"{len(creer(o.dossier, o.manifeste, o.nombre))} fichiers fictifs créés.")
    else:
        ecarts = verifier(o.dossier, o.manifeste)
        for nom in ecarts:
            print(f"différent ou absent : {nom}")
        print(f"{len(ecarts)} écart(s).")
        raise SystemExit(1 if ecarts else 0)
