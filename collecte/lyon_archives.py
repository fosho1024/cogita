"""Archives municipales de Lyon : agenda public (HTML, Drupal) https://www.archives-lyon.fr/agenda?page=N.

Chaque carte donne la date et l'heure, le titre, le type (« Conférence », « Visite »…), le tarif (« Gratuit - Sans
réservation ») et la vignette : pas besoin d'ouvrir les pages. On garde les types où quelqu'un parle.
Lieu : 1 place des Archives, 69002 Lyon (toutes les rencontres ont lieu aux Archives, sauf mention contraire).
"""
import datetime as dt
import os
import re
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer, prix_txt  # noqa: E402

SOURCE = "Archives municipales de Lyon"
VILLES = ["lyon"]
BASE = "https://www.archives-lyon.fr"
TYPES_OK = re.compile(r"conf[ée]rence|rencontre|table[- ]ronde|d[ée]bat|lecture|projection|pr[ée]sentation|causerie|cours|colloque|journ[ée]e d.[ée]tude", re.I)
MOIS = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"])}


def collect(debut, fin):
    res = []
    for page in range(0, 8):
        h = get(f"{BASE}/agenda", {"page": page} if page else None)
        blocs = h.split('<div class="bloc-typique">')[1:]
        if not blocs:
            break
        trop_loin = False
        for b in blocs:
            href = (re.search(r'href="(/evenements/[^"]+)"', b) or [None, None])[1]
            md = re.search(r'class="date">\s*\w+\s+(\d{1,2})(?:er)?\s+([a-zéû]+)\s+(\d{4})(?:\s*-\s*(\d{1,2}):(\d{2}))?', b)
            if not (href and md and md.group(2) in MOIS):
                continue
            jour = dt.date(int(md.group(3)), MOIS[md.group(2)], int(md.group(1)))
            if jour > fin:
                trop_loin = True
                continue
            if jour < debut:
                continue
            typ = texte((re.search(r'class="texte">(.*?)</span>', b, re.S) or [None, ""])[1])
            titre = texte((re.search(r'class="title">(.*?)</span>', b, re.S) or [None, ""])[1])
            if not TYPES_OK.search(typ):
                continue
            encart = texte((re.search(r'class="encart">(.*?)</span>', b, re.S) or [None, ""])[1])
            img = (re.search(r'<img src="([^"]+)"', b) or [None, None])[1]
            acces = "Complet" if re.search(r"complet", encart, re.I) else (
                "Sur inscription" if re.search(r"(?<!sans )r[ée]servation|inscription", encart, re.I) else (
                    "Entrée libre" if re.search(r"sans r[ée]servation|entr[ée]e libre", encart, re.I) else None))
            res.append(fiche(ville="lyon", title=titre, day=jour.isoformat(),
                             start=f"{int(md.group(4)):02d}:{md.group(5)}" if md.group(4) else None, end=None,
                             lieu="Archives municipales de Lyon", adresse="1 place des Archives, 69002 Lyon",
                             arrondissement="2e", prix=prix_txt(txt=encart), acces=acces, url=BASE + href,
                             img=urllib.parse.urljoin(BASE, img) if img else None,
                             credit=SOURCE if img else None, theme=None, source=SOURCE, resume=typ))
        if trop_loin:
            break
        time.sleep(1)
    return res


if __name__ == "__main__":
    lancer(globals())
