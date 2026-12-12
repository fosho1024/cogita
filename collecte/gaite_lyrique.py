"""Gaîté Lyrique : pages mois de l'agenda (HTML Osuny/Hugo, balisé schema.org Event), plus la page de chaque
événement gardé pour le tarif. Le flux RSS `agenda/index.xml` existe mais est vide (vu le 08/12/2026).

On garde : catégorie « Rencontres » (sans musique, danse, ateliers, jeunesse) et, dans les festivals, ce qui
se dit conférence, débat, table ronde, projection-débat, talk, lecture, rencontre.
"""
import datetime as dt
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, og_image, prix_txt, fiche, lancer  # noqa: E402

SOURCE = "Gaîté Lyrique"
VILLES = ["paris"]
BASE = "https://www.gaite-lyrique.net"
PAROLE = re.compile(r"conf[ée]rence|d[ée]bat|table.ronde|rencontre|talk|lecture|discussion|dialogue|masterclass|"
                    r"cin[ée].club|en pr[ée]sence|podcast|projection", re.I)
EXCLU = {"Musique", "Danse", "Ateliers", "Jeunesse", "Solidarités"}
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()


def _jour(ident):
    m = re.match(r"\w+-(\d+)-([^-]+)-(\d{4})", html.unescape(ident))
    if not m:
        return None
    return dt.date(int(m.group(3)), MOIS.index(m.group(2)) + 1, int(m.group(1)))


def collect(debut, fin):
    res, vus = [], set()
    mois, d = [], debut.replace(day=1)
    while d <= fin:
        mois.append(d)
        d = (d + dt.timedelta(days=32)).replace(day=1)
    for m in mois:
        try:
            h = get(f"{BASE}/agenda/{m.year}/{m.month:02d}/")
        except RuntimeError:
            continue
        time.sleep(1)
        for bloc in re.split(r"<li class=events-date><h2 class=events-date-title id=", h)[1:]:
            jour = _jour(bloc[:60].split(">")[0])
            if not jour or not (debut <= jour <= fin):
                continue
            for a in re.findall(r"<article(.*?)</article>", bloc, re.S):
                ti = re.search(r"itemprop=name><a href=(\S+) [^>]*>(.*?)</a>", a)
                if not ti:
                    continue
                url, titre = ti.group(1), texte(ti.group(2))
                st = re.search(r"<p class=event-subtitle>(.*?)</p>", a, re.S)
                sous = texte(st.group(1)) if st else ""
                cats = {texte(c) for c in re.findall(r"agenda/[a-z0-9-]+/>([^<]+)</a>", a)}
                heures = re.findall(r"<time datetime=([\d:]+)>", a)
                if not heures or cats & EXCLU:
                    continue
                if "Rencontres" not in cats and not PAROLE.search(titre + " " + sous):
                    continue
                if (jour, url) in vus:
                    continue
                vus.add((jour, url))
                img = re.search(r'<img src="([^"]+)"', a)
                img = html.unescape(img.group(1)) if img else None
                prix, acces = None, None
                try:
                    p = get(url)
                    info = texte(p)
                    t = re.search(r"Informations pratiques(.{0,200})", info)
                    if t:
                        # « Tarif 1 session : 10€ Tarif 2 sessions : 15€ » : prix de la séance, pas « 10 à 15 € » (12/12/2026).
                        tarif = re.search(r"Tarif(?:\s+1\s+s(?:ession|[ée]ance))?\s*:\s*([^A-Z]{0,40})", t.group(1))
                        prix = prix_txt(txt=tarif.group(1)) if tarif else prix_txt(txt=t.group(1))
                        if re.search(r"complet", t.group(1), re.I):
                            acces = "Complet"
                        elif re.search(r"acc[eè]s libre|entr[ée]e libre", t.group(1), re.I):
                            prix, acces = prix or "Gratuit", "Entrée libre"
                        elif re.search(r"r[ée]servation|inscription", t.group(1), re.I):
                            acces = "Sur inscription"
                    img = img or og_image(p)
                except Exception:
                    pass
                time.sleep(0.5)
                res.append(fiche(ville="paris", title=titre, day=jour.isoformat(), start=heures[0],
                                 end=heures[1] if len(heures) > 1 else None, lieu="Gaîté Lyrique",
                                 adresse="3 bis rue Papin", arrondissement="3e", prix=prix, acces=acces, url=url,
                                 img=img, credit=SOURCE, source=SOURCE, resume=sous or None))
    return res


if __name__ == "__main__":
    lancer(globals())
