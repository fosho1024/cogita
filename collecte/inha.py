"""INHA (Institut national d'histoire de l'art, galerie Colbert, Paris 2e) : page agenda publique (HTML WordPress,
suite par le bouton « Charger plus » en POST). Dates et heures lues dans l'attribut alt du visuel de chaque carte
(« Le 17/12/2026 de 18:30:00 à 19:30:00 » ou « Du 10/12/2026 au 11/12/2026 de … »), puis la page de l'événement
pour l'accès (libre ou sur inscription) et un résumé.

Le flux RSS /agenda/feed/ existe mais ne donne pas les dates des événements. On écarte les formations.
Un colloque sur plusieurs jours (5 au plus) donne une fiche par jour.
"""
import datetime as _dt
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import UA, get, texte, fiche, lancer  # noqa: E402

SOURCE = "INHA"
VILLES = ["paris"]
BASE = "https://www.inha.fr"
JETER = re.compile(r"formation|visite|atelier|webinaire|en ligne", re.I)


def _post(url, data):
    """POST formulaire (fonction locale : _commun.get ne fait que du GET)."""
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(),
                                 headers={"User-Agent": UA, "X-Requested-With": "XMLHttpRequest"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8", "replace")


def _cartes(h):
    for c in re.split(r'<article class="card card-agenda"', h)[1:]:
        a = re.search(r'<a href="([^"]+)"', c)
        alt = re.search(r'<img alt="([^"]*)" src="([^"]+)"', c)
        titre = re.search(r'<p>(.*?)</p>', c, re.S)
        if not (a and alt and titre):
            continue
        m = re.search(r"\((?:Le (\d\d/\d\d/\d{4})|Du (\d\d/\d\d/\d{4}) au (\d\d/\d\d/\d{4})) de (\d\d:\d\d):\d\d à (\d\d:\d\d)", alt.group(1))
        if not m:
            continue
        d0 = _dt.datetime.strptime(m.group(1) or m.group(2), "%d/%m/%Y").date()
        d1 = _dt.datetime.strptime(m.group(3), "%d/%m/%Y").date() if m.group(3) else d0
        cat = re.search(r'class="cat">(.*?)</span>', c, re.S)
        venue = re.search(r'class="venue">.*?</svg>(.*?)</span>', c, re.S)
        yield {"url": a.group(1), "titre": texte(titre.group(1)), "d0": d0, "d1": d1, "h0": m.group(4), "h1": m.group(5),
               "img": alt.group(2).replace("//app/", "/app/"), "cat": texte(cat.group(1)) if cat else "",
               "lieu": texte(venue.group(1)) if venue else ""}


def collect(debut, fin):
    cartes, vus = [], set()
    for page in range(1, 20):
        if page == 1:
            h = get(BASE + "/agenda/")
        else:  # bouton « Charger plus » : POST /ajax/fr/ajax/getEvents (page=N), réponse JSON {view, lastPage}
            r = json.loads(_post(BASE + "/ajax/fr/ajax/getEvents", {"page": page}))
            h = r.get("view") or ""
        lot = [c for c in _cartes(h) if c["url"] not in vus]
        if not lot:
            break
        for c in lot:
            vus.add(c["url"])
            cartes.append(c)
        if min(c["d0"] for c in lot) > fin or (page > 1 and r.get("lastPage")):
            break
        time.sleep(0.5)
    res = []
    for c in cartes:
        if c["d1"] < debut or c["d0"] > fin or JETER.search(c["cat"] + " " + c["titre"] + " " + c["lieu"]):
            continue
        acces, resume = None, c["cat"] or None
        try:
            p = texte(get(c["url"]).split("<main", 1)[-1])
            if re.search(r"libre accès|entrée libre|accès libre", p, re.I):
                acces = "Entrée libre"
            elif re.search(r"sur inscription|inscription obligatoire|réservation obligatoire", p, re.I):
                acces = "Sur inscription"
            m = re.search(r"Intervenants?\s+(.{5,250}?)(?:\s+À propos|\s+Informations|$)", p)
            if m:
                resume = (c["cat"] + " · " if c["cat"] else "") + "Avec " + m.group(1)
        except Exception:
            pass
        time.sleep(0.4)
        lieu = c["lieu"] or "INHA, galerie Colbert"
        ici = lieu.startswith("INHA")
        jours = (c["d1"] - c["d0"]).days
        for k in range(jours + 1 if jours <= 4 else 1):
            d = c["d0"] + _dt.timedelta(days=k)
            if not (debut <= d <= fin):
                continue
            res.append(fiche(ville="paris", title=c["titre"], day=d.isoformat(), start=c["h0"], end=c["h1"],
                             lieu=lieu, adresse="2 rue Vivienne" if ici else None, arrondissement="2e" if ici else None,
                             prix="Gratuit" if ici else None, acces=acces, url=c["url"], img=c["img"], credit=SOURCE,
                             source=SOURCE, resume=resume))
    return res


if __name__ == "__main__":
    lancer(globals())
