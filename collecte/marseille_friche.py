"""Friche la Belle de Mai (Marseille 3e) : rencontres et présentations de livres.

Méthode : page agenda HTML filtrée par catégorie (`/agenda/?categorie=rencontre` et `litterature-edition`) ;
chaque carte porte sa date (`data-date`), son heure, son entrée et son visuel. L'API WordPress demande une connexion
(401), elle n'est pas utilisée. robots.txt : rien d'interdit sur /agenda/.
"""
import html
import urllib.parse
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _commun import fiche, get, lancer, prix_txt, texte  # noqa: E402

SOURCE = "Friche la Belle de Mai"
VILLES = ["marseille"]
BASE = "https://www.lafriche.org/agenda/"
EXCLURE = re.compile(r"\bloto\b|concert|dj\b|all night|march[ée] paysan|atelier|visite flash", re.I)


def _heures(s):
    m = re.match(r"(\d{1,2})h(\d{2})?(?:\s*-\s*(\d{1,2})h(\d{2})?)?$", s.strip())
    if not m:
        return None, None
    d = f"{int(m.group(1)):02d}:{m.group(2) or '00'}"
    f = f"{int(m.group(3)) % 24:02d}:{m.group(4) or '00'}" if m.group(3) else None
    return d, f


def collect(debut, fin):
    vus, fiches = set(), []
    for cat in ("rencontre", "litterature-edition"):
        h = get(BASE, {"categorie": cat})
        time.sleep(1.5)
        for c in re.split(r'<div class="event thumb', h)[1:]:
            d = re.search(r'data-date="(\d{4}-\d\d-\d\d)"', c)
            u = re.search(r'href="(https://www\.lafriche\.org/evenements/[^"]+)"', c)
            if not d or not u or (u.group(1), d.group(1)) in vus:
                continue
            vus.add((u.group(1), d.group(1)))
            if not debut.isoformat() <= d.group(1) <= fin.isoformat():
                continue
            titre = re.search(r"<h\d[^>]*>(.*?)</h\d>", c, re.S)
            titre = texte(titre.group(1)) if titre else None
            ps = [texte(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", c, re.S)]
            ps = [p for p in ps if p]
            cats = [texte(x) for x in re.findall(r'class="tag"[^>]*>(.*?)</a>', c, re.S)]
            if not titre or EXCLURE.search(titre + " " + " ".join(ps[:1])):
                continue
            if "Rencontre" not in cats and not re.search(r"rencontre|lecture|discussion|d[ée]bat|conf[ée]rence|"
                                                          r"retour sur|en pr[ée]sence|table ronde", " ".join(ps), re.I):
                continue
            start = end = None
            for p in ps:
                s, e = _heures(p)
                if s:
                    start, end = s, e
                    break
            prix = next((prix_txt(txt=p) for p in ps if prix_txt(txt=p)), None)
            acces = "Complet" if "Complet" in ps else ("Entrée libre" if "Entrée libre" in ps else None)
            img = re.search(r'<img[^>]+src="([^"]+)"', c)
            resume = " ".join(p for p in ps[:2] if not _heures(p)[0])
            fiches.append(fiche(ville="marseille", title=titre, day=d.group(1), start=start, end=end,
                                lieu="Friche la Belle de Mai", adresse="41 rue Jobin", arrondissement="3e",
                                prix=prix, acces=acces, url=u.group(1),
                                img=urllib.parse.quote(html.unescape(img.group(1)), safe=":/?&=%@") if img else None, credit=SOURCE, source=SOURCE,
                                resume=resume))
    return fiches


if __name__ == "__main__":
    lancer(globals())
