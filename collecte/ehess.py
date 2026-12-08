"""EHESS : page agenda publique (`/jcms/kmo_28682/fr/agenda`, HTML Jalios, triée de la plus récente à la plus ancienne, on lit les 60 premières cartes).

Chaque carte donne type, titre, date de début (jour, mois, heure), ville et vignette. On garde les cartes situées à
Paris (ou sans ville) et on écarte soutenances et appels. Pas de requête par événement : robots.txt demande 10 s
entre deux requêtes, la liste suffit. Le lieu précis n'est pas sur la carte (champ lieu = « EHESS »).
"""
import html as _html
import os
import re
import sys
import datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer  # noqa: E402

SOURCE = "EHESS"
VILLES = ["paris"]
BASE = "https://www.ehess.fr/"
MOIS = {"janv": 1, "févr": 2, "mars": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "août": 8, "sept": 9,
        "oct": 10, "nov": 11, "déc": 12}
EXCLURE = re.compile(r"soutenance|appel à|candidature|prix de thèse|habilitation|portes ouvertes", re.I)


def _cartes(page_html):
    for href, c in re.findall(r'<a class="jnews-event-card[^"]*" href="([^"]+)">(.*?)</a>', page_html, re.S):
        dates = re.findall(r'<div class="date">(.*?)</div>', c, re.S)
        if not dates:
            continue
        bornes = []
        for d in dates:
            j = re.search(r'chiffre-cle">(\d+)</p>', d)
            m = re.search(r'month">\s*([^\s<]+)\.?\s+(\d{4})', d)
            h = re.search(r'hour">\s*(\d\d)h(\d\d)', d)
            if j and m and m.group(1).rstrip(".").lower() in MOIS:
                bornes.append((dt.date(int(m.group(2)), MOIS[m.group(1).rstrip(".").lower()], int(j.group(1))),
                               f"{h.group(1)}:{h.group(2)}" if h else None))
        if not bornes:
            continue
        titre = re.search(r'jnews-event-title">(.*?)</p>', c, re.S)
        cat = re.search(r'meta-cat[^>]*>(.*?)</span>', c, re.S)
        ville = re.search(r'</span>\s*</span>\s*<p class="jnews-event-title">.*?</p>\s*<p class="subtitle">(.*?)</p>', c, re.S)
        img = re.search(r'<img src="([^"]+)"', c)
        yield {"url": BASE + _html.unescape(href).lstrip("/"), "titre": texte(titre.group(1)) if titre else "",
               "cat": texte(cat.group(1)) if cat else "", "ville": texte(ville.group(1)) if ville else "",
               "bornes": bornes, "img": BASE + _html.unescape(img.group(1)) if img and not img.group(1).startswith("data:") else None}


def collect(debut, fin):
    res = []
    for c in _cartes(get(BASE + "jcms/kmo_28682/fr/agenda-de-l-ehess", {"start": 0, "pageSize": 60, "pagerAll": "false", "reverse": "false"}, timeout=60)):
        j0, h0 = c["bornes"][0]
        j1 = c["bornes"][-1][0]
        if j0 > fin or j1 < debut or not c["titre"]:
            continue
        if EXCLURE.search(c["titre"] + " " + c["cat"]):
            continue
        if c["ville"] and not re.search(r"paris", c["ville"], re.I):
            continue  # Marseille, Toulouse, Aubervilliers (Campus Condorcet), en ligne…
        if j0 < debut and (j1 - j0).days > 7:
            continue  # cycle commencé depuis longtemps : pas de date de séance sur la carte
        jour = max(j0, debut)
        res.append(fiche(ville="paris", title=c["titre"], day=jour.isoformat(), start=h0 if jour == j0 else None,
                         lieu="EHESS", url=c["url"], img=c["img"], credit=SOURCE, source=SOURCE, resume=c["cat"] or None))
    return res


if __name__ == "__main__":
    lancer(globals())
