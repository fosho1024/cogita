"""Université du Temps Libre d'Aix-Marseille Université (UTL) : conférences et rencontres littéraires ouvertes à tous.

Méthode : flux RSS public du site (`/rss.xml`, 10 dernières actualités), puis une requête par actualité :
le bloc « Informations » donne date, heures, lieu et tarif (« Mardi 8 décembre 2026 - 14h30-16h15 | UTL Marseille :
11 rue Edmond Rostand | Tarif : 7 euros »). On garde ce qui a lieu à Marseille (les séances d'Aix sont écartées).
Le programme mensuel complet n'existe qu'en PDF (non lu). robots.txt : seul /node/add/ est interdit.
"""
import datetime as dt
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _commun import fiche, get, lancer, prix_txt, texte  # noqa: E402

SOURCE = "Université du Temps Libre (Aix-Marseille Université)"
VILLES = ["marseille"]
BASE = "https://utl.univ-amu.fr"
MOIS = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"])}


def arr_marseille(cp):
    m = re.match(r"130(\d\d)$", str(cp or "").strip())
    if not m or not 1 <= int(m.group(1)) <= 16:
        return None
    n = int(m.group(1))
    return "1er" if n == 1 else f"{n}e"


def collect(debut, fin):
    rss = get(BASE + "/rss.xml")
    liens = re.findall(r"<link>(https://utl\.univ-amu\.fr/fr/actualites/[^<]+)</link>", rss)
    fiches = []
    for url in liens:
        if "marseille" not in url:
            continue
        time.sleep(1.5)
        try:
            h = get(url)
        except RuntimeError as e:
            print("  saut :", e)
            continue
        t = texte(h)
        m = re.search(r"Informations\s+(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\s+(\d{1,2})(?:er)?\s+("
                      + "|".join(MOIS) + r")\s+(\d{4})\s*[-,]\s*(\d{1,2})h(\d{2})?(?:\s*-\s*(\d{1,2})h(\d{2})?)?\s*(.{0,200})",
                      t, re.I)
        if not m:
            continue
        jour = dt.date(int(m.group(3)), MOIS[m.group(2).lower()], int(m.group(1)))
        if not debut <= jour <= fin:
            continue
        reste = m.group(8)
        ml = re.match(r"(.+?)\s*:\s*(.+?)(?:,?\s+(130\d\d)(?:\s+Marseille)?)?\.?\s+(?=Tarif|Nous suivre|Inscription|Entr)", reste)
        lieu = ml.group(1).strip() if ml else None
        if lieu and re.search(r"\baix\b", lieu, re.I) and "marseille" not in lieu.lower():
            continue
        tarif = re.search(r"Tarif\s*:\s*(.+?)(?=\s+Nous suivre|$)", reste)
        titre = re.search(r"<title>(.*?) \| Universit", h, re.S)
        titre = texte(titre.group(1)) if titre else None
        if not titre:
            continue
        titre = re.sub(r"^(Conf[ée]rence|UTL)\s+Marseille\s*-\s*", "", texte(titre))
        img = re.search(r'src="(/system/files/styles/[^"]+)"', h)
        intro = re.search(r'<h1[^>]*>(.*?)</h1>', h, re.S)
        fiches.append(fiche(ville="marseille", title=titre, day=jour.isoformat(),
                            start=f"{int(m.group(4)):02d}:{m.group(5) or '00'}",
                            end=f"{int(m.group(6)):02d}:{m.group(7) or '00'}" if m.group(6) else None,
                            lieu=lieu, adresse=ml.group(2).strip() if ml else None,
                            arrondissement=arr_marseille(ml.group(3)) if ml else None,
                            prix=prix_txt(txt=tarif.group(1)) if tarif else None,
                            acces=None,
                            url=url, img=BASE + img.group(1).replace("&amp;", "&") if img else None,
                            credit="UTL Aix-Marseille Université", source=SOURCE,
                            resume=texte(intro.group(1)) if intro else None))
    return fiches


if __name__ == "__main__":
    lancer(globals())
