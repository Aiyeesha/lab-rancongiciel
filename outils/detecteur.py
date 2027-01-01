#!/usr/bin/env python3
"""Surveille un partage et alerte si des fichiers deviennent illisibles en masse.

Deux règles :
- témoin : le fichier que personne n'utilise est modifié ou disparaît ;
- masse : au moins SEUIL fichiers à contenu quasi aléatoire, nouveaux ou
  modifiés, pendant la FENETRE.

L'alerte part dans le journal système (JSON) et dans un fichier d'état. Le
détecteur ne coupe rien : l'isolement est décidé par une personne (isoler.yml).
"""
import argparse
import json
import math
import time
from collections import Counter, deque
from pathlib import Path

from donnees_test import TEMOIN, empreinte

# Formats déjà compressés : leur contenu paraît toujours aléatoire.
COMPRESSES = {".zip", ".7z", ".gz", ".jpg", ".jpeg", ".png", ".mp4", ".pdf", ".docx", ".xlsx", ".pptx"}
ENTROPIE_MIN = 7.5
TAILLE_MIN = 1024


def entropie(donnees: bytes) -> float:
    """Entropie de Shannon, de 0 (répétitif) à 8 bits par octet (aléatoire)."""
    n = len(donnees)
    return -sum(c / n * math.log2(c / n) for c in Counter(donnees).values()) if n else 0.0


def suspect(chemin: Path) -> bool:
    if chemin.suffix.lower() in COMPRESSES:
        return False
    try:
        with chemin.open("rb") as f:
            debut = f.read(65536)
    except OSError:
        return False
    return len(debut) >= TAILLE_MIN and entropie(debut) >= ENTROPIE_MIN


class Detecteur:
    def __init__(self, dossier: Path, seuil: int = 10, fenetre: float = 30.0):
        self.dossier, self.seuil, self.fenetre = dossier, seuil, fenetre
        self.etat = self._lire()
        self.suspects: deque = deque()
        temoin = dossier / TEMOIN
        self.temoin = empreinte(temoin) if temoin.is_file() else None

    def _lire(self) -> dict:
        vus = {}
        for p in self.dossier.rglob("*"):
            try:
                if p.is_file() and not p.is_symlink():
                    s = p.stat()
                    vus[p] = (s.st_mtime_ns, s.st_size)
            except OSError:
                continue  # disparu entre la liste et la lecture
        return vus

    def _temoin_touche(self) -> bool:
        if self.temoin is None:
            return False
        try:
            return empreinte(self.dossier / TEMOIN) != self.temoin
        except OSError:
            return True

    def passe(self, maintenant: float) -> dict | None:
        """Une vérification. Renvoie l'alerte, ou None."""
        nouveau = self._lire()
        for p, s in nouveau.items():
            if self.etat.get(p) != s and suspect(p):
                self.suspects.append((maintenant, p))
        self.etat = nouveau
        while self.suspects and maintenant - self.suspects[0][0] > self.fenetre:
            self.suspects.popleft()
        masse = len({p for _, p in self.suspects}) >= self.seuil
        temoin = self._temoin_touche()
        if not (masse or temoin):
            return None
        return {
            "alerte": "rancongiciel_probable",
            "regle": "+".join(r for r, ok in (("masse", masse), ("temoin", temoin)) if ok),
            "debut": self.suspects[0][0] if self.suspects else maintenant,
            "detection": maintenant,
            "fichiers_suspects": len({p for _, p in self.suspects}),
        }


def surveiller(dossier: Path, sortie: Path, seuil: int, fenetre: float, intervalle: float) -> None:
    detecteur = Detecteur(dossier, seuil, fenetre)
    print(json.dumps({"message": "surveillance_demarree", "fichiers": len(detecteur.etat)}), flush=True)
    while True:
        alerte = None if sortie.exists() else detecteur.passe(time.time())
        if alerte:
            temporaire = sortie.with_suffix(".tmp")
            temporaire.write_text(json.dumps(alerte), encoding="utf-8")
            temporaire.rename(sortie)
            print(json.dumps(alerte), flush=True)
        time.sleep(intervalle)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--dossier", type=Path, required=True)
    a.add_argument("--sortie", type=Path, required=True)
    a.add_argument("--seuil", type=int, default=10)
    a.add_argument("--fenetre", type=float, default=30.0)
    a.add_argument("--intervalle", type=float, default=1.0)
    o = a.parse_args()
    surveiller(o.dossier, o.sortie, o.seuil, o.fenetre, o.intervalle)
