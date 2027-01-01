#!/usr/bin/env python3
"""Choisit la dernière sauvegarde terminée avant le début de l'attaque.

Lit « restic snapshots --json » sur l'entrée standard, affiche l'identifiant.
"""
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path


def lire_date(texte: str) -> datetime:
    # restic écrit des nanosecondes ; Python n'accepte que six décimales.
    return datetime.fromisoformat(re.sub(r"(\.\d{6})\d+", r"\1", texte).replace("Z", "+00:00"))


def choisir(sauvegardes: list, debut: float, marge: float = 2.0) -> str | None:
    """`marge` : secondes retirées, car l'attaque commence avant d'être vue."""
    limite = datetime.fromtimestamp(debut).astimezone() - timedelta(seconds=marge)
    saines = [s for s in sauvegardes if lire_date(s["time"]) < limite]
    return max(saines, key=lambda s: lire_date(s["time"]))["id"] if saines else None


if __name__ == "__main__":
    alerte = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    choix = choisir(json.load(sys.stdin) or [], alerte["debut"])
    if not choix:
        raise SystemExit("Aucune sauvegarde antérieure à l'attaque.")
    print(choix)
