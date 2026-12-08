"""Forum des images : agenda public (HTML Drupal), vues « ce mois-ci » et « le mois prochain », puis la page
de chaque séance retenue (tarif, phrase « En présence de … », image de partage).

Types gardés (champ « type de séance » des cartes) : Film + débat, Master class, Les cours du vendredi, Cinéphilo,
Conférence, Work In Progress, Ciné-rencontre ; plus les « Film » dont le titre annonce une rencontre ou un débat.
"""
import datetime as dt
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, og_image, prix_txt, fiche, lancer  # noqa: E402

SOURCE = "Forum des images"
VILLES = ["paris"]
BASE = "https://www.forumdesimages.fr"
TYPES = re.compile(r"débat|master ?class|cours du vendredi|cinéphilo|conférence|work in progress|rencontre|leçon", re.I)
TITRE_PARLE = re.compile(r"rencontre|en présence|débat|dialogue|conférence|masterclass|leçon", re.I)
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]


def _jour(s, debut):
    m = re.search(r"(\d{1,2}) ([a-zéû]+) à (\d{1,2})h(\d{2})?", s)
    if not m or m.group(2) not in MOIS:
        return None, None
    mois = MOIS.index(m.group(2)) + 1
    an = debut.year + (1 if mois < debut.month - 6 else 0)
    return dt.date(an, mois, int(m.group(1))), f"{int(m.group(3)):02d}:{m.group(4) or '00'}"


def collect(debut, fin):
    res, vus = [], set()
    for quand in ("month", "next_month"):
        page = get(BASE + "/agenda", {"program": "", "type": "", "date": quand})
        time.sleep(0.5)
        for a in re.findall(r'<article class="session-calendar-teaser-item.*?</article>', page, re.S):
            typ = texte((re.search(r'field-type-session">(.*?)</div>', a, re.S) or [None, ""])[1])
            h3 = re.search(r'<h3>\s*<a href="([^"]+)"><span>(.*?)</span>', a, re.S)
            dtt = re.search(r'field-datetime">\s*(.*?)\s*<', a)
            if not (h3 and dtt):
                continue
            titre = texte(h3.group(2))
            if not (TYPES.search(typ) or (typ == "Film" and TITRE_PARLE.search(titre))):
                continue
            jour, heure = _jour(texte(dtt.group(1)), debut)
            if not jour or not (debut <= jour <= fin):
                continue
            url = BASE + h3.group(1) if h3.group(1).startswith("/") else h3.group(1)
            if (url, jour, heure) in vus:
                continue
            vus.add((url, jour, heure))
            cycle = texte((re.search(r'cycle-name">\s*<a[^>]*>(.*?)</a>', a, re.S) or [None, ""])[1])
            de = ", ".join(texte(x) for x in re.findall(r"<li>(.*?)</li>",
                                                         (re.search(r'class="directors">(.*?)</div>', a, re.S) or [None, ""])[1]))
            img = re.search(r'<img[^>]+src="([^"]+)"', a)
            cap = re.search(r'media-image-caption">(.*?)</figcaption>', a, re.S)
            prix = presence = None
            try:
                p = get(url)
                L = [x.strip() for x in html.unescape(re.sub(r"<[^>]+>", "\n", re.sub(
                    r"<(script|style|svg)[^>]*>.*?</\1>", "", p, flags=re.S))).split("\n") if x.strip()]
                zone = L[30:70]
                ligne_prix = next((x for x in zone if re.search(r"€|gratuit|entrée libre", x, re.I)
                                   and not re.search(r"carte|abonnement|illimit|étudiant", x, re.I)), None)
                prix = prix_txt(txt=ligne_prix) if ligne_prix else None
                presence = next((x for x in zone if re.search(r"en présence|présentée? par|animée? par", x, re.I)), None)
                img_og = og_image(p)
            except RuntimeError:
                img_og = None
            time.sleep(0.3)
            if de and typ.startswith("Film"):
                titre = f"{titre}, de {de}"
            res.append(fiche(ville="paris", title=titre, day=jour.isoformat(), start=heure,
                             lieu="Forum des images", adresse="2 rue du Cinéma, Forum des Halles", arrondissement="1er",
                             prix=prix, url=url,
                             img=(BASE + html.unescape(img.group(1))) if img else img_og,
                             credit=(texte(cap.group(1)) if cap and texte(cap.group(1)) else SOURCE),
                             theme="cinema", source=SOURCE,
                             resume=" · ".join(x for x in (typ, cycle, presence) if x) or None))
    return res


if __name__ == "__main__":
    lancer(globals())
