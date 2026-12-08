"""Libraires du Sud (association des librairies indépendantes de la Région Sud) : rencontres en librairie à Marseille.

Méthode : API publique The Events Calendar (`/wp-json/tribe/events/v1/events`), filtrée sur la ville du lieu.
Les simples séances de dédicace (sans rencontre, lecture ni échange annoncés) sont écartées.
robots.txt : seul /wp-admin/ est interdit.
"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _commun import fiche, get_json, lancer, prix_txt, texte  # noqa: E402

SOURCE = "Libraires du Sud"
VILLES = ["marseille"]
API = "https://www.librairesdusud.com/wp-json/tribe/events/v1/events"
PARLE = re.compile(r"[ée]change|lecture|discussion|conf[ée]rence|d[ée]bat|table ronde|entretien|"
                   r"pr[ée]sentation|causerie|conversation", re.I)


def arr_marseille(cp):
    m = re.match(r"130(\d\d)$", str(cp or "").strip())
    if not m or not 1 <= int(m.group(1)) <= 16:
        return None
    n = int(m.group(1))
    return "1er" if n == 1 else f"{n}e"


def collect(debut, fin):
    fiches, page = [], 1
    while True:
        d = get_json(API, {"start_date": debut.isoformat(), "end_date": fin.isoformat() + " 23:59:59",
                           "per_page": 50, "page": page})
        for e in d.get("events", []):
            v = e.get("venue") if isinstance(e.get("venue"), dict) else {}
            if "marseille" not in (v.get("city") or "").lower():
                continue
            titre = texte(e["title"])
            desc = texte(e.get("description"))
            if re.search(r"d[ée]dicace", titre + " " + desc, re.I) and not PARLE.search(desc):
                continue
            if re.search(r"atelier|concert|spectacle", titre, re.I) and not PARLE.search(titre):
                continue
            img = e.get("image") if isinstance(e.get("image"), dict) else {}
            fiches.append(fiche(ville="marseille", title=titre, day=e["start_date"][:10],
                                start=None if e.get("all_day") else e["start_date"][11:16],
                                end=None if e.get("all_day") or e["end_date"] == e["start_date"] else e["end_date"][11:16],
                                lieu=v.get("venue"), adresse=v.get("address"), arrondissement=arr_marseille(v.get("zip")),
                                prix=prix_txt(txt=e.get("cost")),
                                acces="Sur inscription" if re.search(r"inscription (obligatoire|conseill|recommand)|sur inscription|r[ée]servation (obligatoire|conseill)", desc, re.I) else None,
                                url=e["url"], img=img.get("url"), credit=SOURCE, source=SOURCE,
                                resume=re.sub(r"^\S+ \d{1,2} \S+ \d{1,2}h\d{0,2}\s*[–-]\s*\d{1,2}h\d{0,2}\s*", "", desc)))
        if page >= int(d.get("total_pages") or 1):
            return fiches
        page += 1
        time.sleep(1)


if __name__ == "__main__":
    lancer(globals())
