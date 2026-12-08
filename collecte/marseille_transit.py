"""Librairie Transit (51 boulevard de la Libération, Marseille 1er) : présentations de livres et rencontres.

Méthode : rubrique HTML « Évènements » (SPIP, articles du plus récent au plus ancien), puis une requête par article
récent (8 au plus) : date et heure sous le bandeau « Évènements » (« Mardi 8 décembre à 19 h »), lieu, visuel og:image.
robots.txt : Crawl-delay 1 → pause 1,5 s. Le site contient des liens indésirables injectés (spam), ignorés.
"""
import datetime as dt
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _commun import fiche, get, lancer, og_image, texte  # noqa: E402

SOURCE = "Librairie Transit"
VILLES = ["marseille"]
BASE = "https://www.transit-librairie.org/"
MOIS = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"])}


def arr_marseille(cp):
    m = re.match(r"130(\d\d)$", str(cp or "").strip())
    if not m or not 1 <= int(m.group(1)) <= 16:
        return None
    n = int(m.group(1))
    return "1er" if n == 1 else f"{n}e"


def collect(debut, fin):
    h = get(BASE + "-Evenements-")
    liens = []
    for a in re.findall(r'href="([A-Za-z][\w-]+)"', h):
        # les articles d'évènements ont un titre en minuscules (« Presentation-de-… ») ; les slugs en capitales
        # sont la colonne des nouveautés
        if a != a.upper() and not a.startswith(("spip", "http")) and a not in liens:
            liens.append(a)
    fiches = []
    for a in liens[:8]:
        time.sleep(1.5)
        try:
            p = get(BASE + a)
        except RuntimeError as e:
            print("  saut :", e)
            continue
        p = re.sub(r"<a [^>]*escort[^>]*>.*?</a>", "", p, flags=re.S)
        t = texte(re.sub(r"<(nav|header)[^>]*>.*?</\1>", " ", p, flags=re.S))
        m = re.search(r"[ÉE]v[èe]nements\s+(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)?\s*(\d{1,2})(?:er)?\s+("
                      + "|".join(MOIS) + r")(?:\s+(\d{4}))?\s+à\s+(\d{1,2})\s*h\s*(\d{2})?\s*(.{0,120})", t, re.I)
        if not m:
            continue
        mois = MOIS[m.group(2).lower()]
        an = int(m.group(3)) if m.group(3) else (debut.year if mois >= debut.month - 1 else debut.year + 1)
        jour = dt.date(an, mois, int(m.group(1)))
        if not debut <= jour <= fin:
            continue
        lieu_txt = m.group(6)
        lieu = adresse = cp = None
        ml = re.match(r"(.+?) - (\d+[^-]*?) - Marseille,? (130\d\d)", lieu_txt)
        if ml:
            lieu, adresse, cp = ml.group(1).strip(), ml.group(2).strip(), ml.group(3)
        titre = re.search(r"<h2>(.*?)</h2>", p, re.S) or re.search(r"<title>(.*?) - Transit", p, re.S)
        titre = texte(titre.group(1)) if titre else a.replace("-", " ")
        deja_avec = bool(re.search(r"\sAvec\s", titre))
        titre = re.sub(r"\s+Avec\s+", ", avec ", titre)
        avec = re.search(r"<h2>.*?</h2>\s*(?:<[^>]+>\s*)*Avec\s*(?:<[^>]+>\s*)*([^<]{3,150})", p, re.S | re.I)
        fin_titre = t.find(titre.split(", avec ")[-1][-25:], m.end())
        resume = re.match(r"\s*(.{40,400})", t[fin_titre + 25:]) if fin_titre > 0 else None
        fiches.append(fiche(ville="marseille", title=titre + (f", avec {texte(avec.group(1))}" if avec and not deja_avec else ""),
                            day=jour.isoformat(), start=f"{int(m.group(4)):02d}:{m.group(5) or '00'}",
                            lieu=lieu or "Librairie Transit", adresse=adresse or "51 boulevard de la Libération",
                            arrondissement=arr_marseille(cp) if cp else "1er", prix=None, acces=None,
                            url=BASE + a, img=og_image(p), credit=SOURCE, source=SOURCE,
                            resume=resume.group(1) if resume else None))
    return fiches


if __name__ == "__main__":
    lancer(globals())
