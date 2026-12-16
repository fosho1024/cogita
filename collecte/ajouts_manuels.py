"""Confs ajoutées à la main, vérifiées une à une sur leur page officielle (collecte/ajouts_manuels.json).

Sert quand une source n'a pas de collecteur (petite salle, tiers-lieu, séance spéciale) ou quand une semaine
est creuse. Les retraits et corrections d'heure du même fichier sont appliqués par traitement/assembler.py.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import fiche, lancer  # noqa: E402

FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ajouts_manuels.json")


def collect(debut, fin):
    out = []
    for a in json.load(open(FICHIER)).get("ajouts", []):
        if debut.isoformat() <= a["day"] <= fin.isoformat():
            out.append(fiche(ville=a.get("ville", "paris"), credit=a.get("source"), **{k: v for k, v in a.items()
                       if k not in ("ville", "verifie_le", "credit")}))
    return out


if __name__ == "__main__":
    lancer(globals())
