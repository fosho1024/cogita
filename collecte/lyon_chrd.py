"""CHRD, Centre d'histoire de la Résistance et de la Déportation (Lyon 7e) : agenda public (HTML, Drupal)
https://www.chrd.lyon.fr/agenda?page=N, puis la page de l'événement retenu pour le visuel (og:image).

Les cartes donnent la date et l'heure (« Le 10 décembre 2026 à 18h30 », « Le 14 janvier 2027, de 18h30 à 20h00 »)
et le type (« Conférence », « Visite guidée »…). On garde conférences, rencontres, débats, projections, lectures
(hors jeune public) ; les visites, parcours et séries « Du … au … » sont écartés. La liste n'est pas triée strictement
par date : on lit toutes les pages (5 à 6).
"""
import datetime as dt
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer, og_image, prix_txt  # noqa: E402

SOURCE = "CHRD (Centre d'histoire de la Résistance et de la Déportation)"
VILLES = ["lyon"]
BASE = "https://www.chrd.lyon.fr"
TYPES_OK = re.compile(r"conf[ée]rence|rencontre|d[ée]bat|table[- ]ronde|projection|lecture|t[ée]moignage", re.I)
TYPES_NON = re.compile(r"visite|atelier|parcours|jeu", re.I)
MOIS = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"])}


def _h(s):
    if not s:
        return None
    m = re.match(r"(\d{1,2})h(\d{2})?", s)
    return f"{int(m.group(1)):02d}:{m.group(2) or '00'}" if m else None


def collect(debut, fin):
    cartes = {}
    for page in range(0, 8):
        h = get(f"{BASE}/agenda", {"page": page} if page else None)
        arts = re.findall(r'<article role="article" about="([^"]+)"(.*?)</article>', h, re.S)
        if not arts:
            break
        for href, b in arts:
            cartes.setdefault(href, b)
        if f"page={page + 1}" not in h:
            break
        time.sleep(1)

    res = []
    for href, b in cartes.items():
        g = lambda c: texte((re.search(r'class="' + c + r'[^"]*">(.*?)</div>', b, re.S) or [None, ""])[1])
        date_txt, typ, etiq = g("date"), g("objet"), g("etiquette")
        titre = texte((re.search(r'card-title">(.*?)</h3>', b, re.S) or [None, ""])[1])
        md = re.match(r"Le (\d{1,2})(?:er)? ([a-zéû]+) (\d{4})(?:,? (?:à|de) (\d{1,2}h\d{0,2}))?(?: à (\d{1,2}h\d{0,2}))?", date_txt)
        if not (md and md.group(2) in MOIS):
            continue  # séries « Du … au … » : visites et ateliers
        jour = dt.date(int(md.group(3)), MOIS[md.group(2)], int(md.group(1)))
        if not (debut <= jour <= fin) or "jeune public" in etiq.lower():
            continue
        if not TYPES_OK.search(typ) or TYPES_NON.search(typ):
            continue
        url = BASE + href
        time.sleep(1)
        img = resume = None
        try:
            p = get(url)
            main = p[p.find("<main"):]
            m = re.search(r'<img[^>]+src="(/sites/chrd/files/styles/large/[^"]+)"', main)
            img = og_image(p) or (BASE + m.group(1).replace("&amp;", "&") if m else None)
            t = texte(main)
            if "Retour " in t:  # le texte de l'événement suit « Retour <type> »
                resume = re.sub(r"^" + re.escape(typ) + r"\s+", "", t.split("Retour ", 1)[1]).strip() or None
        except Exception as e:
            print("  page illisible", url, e, file=sys.stderr)
        res.append(fiche(ville="lyon", title=titre, day=jour.isoformat(), start=_h(md.group(4)), end=_h(md.group(5)),
                         lieu="CHRD", adresse="14 avenue Berthelot, 69007 Lyon", arrondissement="7e",
                         prix=prix_txt(txt=etiq), acces=None, url=url, img=img, credit=SOURCE if img else None,
                         theme="histoire", source=SOURCE, resume=resume))
    return res


if __name__ == "__main__":
    lancer(globals())
