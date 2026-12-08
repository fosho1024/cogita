"""macLYON, musée d'art contemporain (Lyon 6e) : agenda public (HTML, Drupal) https://www.mac-lyon.com/fr/agenda?page=N,
puis la page de l'événement retenu (« Jeudi 10 décembre 2026 - 11:00 », tarif, lieu, crédit photo).

Chaque carte donne titre, sous-titre, date et type (« Rencontre », « Visite », « Atelier », « Exposition »…) et le
visuel. On garde Rencontre, Conférence, Projection, Table ronde (les visites, ateliers, performances et
expositions sont écartés).
"""
import datetime as dt
import os
import re
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer, prix_txt  # noqa: E402

SOURCE = "macLYON"
VILLES = ["lyon"]
BASE = "https://www.mac-lyon.com"
TYPE_OK = re.compile(r"rencontre|conf[ée]rence|projection|table[- ]ronde|d[ée]bat|lecture", re.I)
MOIS = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"])}
RE_DATE = re.compile(r"(\d{1,2})(?:er)? ([a-zéû]+) (\d{4})")


def collect(debut, fin):
    retenus = []
    for page in range(0, 6):
        h = get(f"{BASE}/fr/agenda", {"page": page} if page else None)
        cartes = h.split('<div class="strate">')[1:]
        if not cartes:
            break
        for b in cartes:
            href = (re.search(r'href="(/fr/programmation/[^"]+)"', b) or [None, None])[1]
            typ = texte((re.search(r'<span class="bold">(.*?)</span>', b, re.S) or [None, ""])[1]).lstrip("- ")
            dtxt = texte((re.search(r'<span class="date">(.*?)</span>', b, re.S) or [None, ""])[1])
            md = RE_DATE.search(dtxt)
            if not (href and md and md.group(2) in MOIS) or not TYPE_OK.search(typ) or dtxt.startswith(("Jusqu", "Du ")):
                continue
            jour = dt.date(int(md.group(3)), MOIS[md.group(2)], int(md.group(1)))
            if not (debut <= jour <= fin):
                continue
            titre = texte((re.search(r'class="item-title">(.*?)</h2>', b, re.S) or [None, ""])[1])
            sous = texte((re.search(r'class="item-subtitle[^"]*">(.*?)</p>', b, re.S) or [None, ""])[1])
            img = (re.search(r'<img[^>]+src="([^"]+)"', b) or [None, None])[1]
            retenus.append((BASE + href, titre, sous, jour, img))
        if f"page={page + 1}" not in h:
            break
        time.sleep(1)

    res = []
    for url, titre, sous, jour, img in retenus:
        time.sleep(1)
        start = prix = acces = lieu = credit = resume = None
        try:
            p = get(url)
            t = texte(p[p.find("<main"):])
            m = re.search(r"\d{4} - (\d{1,2}):(\d{2}) ajouter", t)
            if m:
                start = f"{int(m.group(1)):02d}:{m.group(2)}"
            tarif = (re.search(r"Tarif (.{0,80}?) Informations", t) or [None, ""])[1]
            prix = prix_txt(txt=tarif)
            if re.search(r"sans r[ée]servation", tarif, re.I):
                acces = "Entrée libre"
            elif re.search(r"r[ée]servation|inscription", tarif, re.I):
                acces = "Sur inscription"
            lieu = (re.search(r"Lieu (.{0,80}?)\.? Restez", t) or [None, None])[1]
            credit = (re.search(r"(?:Photo|©)\s*:?\s*([^.]{2,60}?) Accueil Agenda", t) or [None, None])[1]
            resume = (re.search(r"Contenu (.*)", t) or [None, None])[1]
        except Exception as e:
            print("  page illisible", url, e, file=sys.stderr)
        if lieu and "hors les murs" not in lieu.lower():
            lieu = "macLYON, " + re.sub(r"^Dans l'|\s*(?:du|au) macLYON", "", lieu) if "macLYON" in lieu else lieu
        res.append(fiche(ville="lyon", title=titre if not sous else f"{titre}", day=jour.isoformat(), start=start,
                         end=None, lieu=lieu or "macLYON", adresse="81 quai Charles de Gaulle, 69006 Lyon",
                         arrondissement="6e", prix=prix, acces=acces, url=url,
                         img=urllib.parse.urljoin(BASE, img) if img else None,
                         credit=(credit or SOURCE) if img else None, theme="art", source=SOURCE,
                         resume=resume or sous or None))
    return res


if __name__ == "__main__":
    lancer(globals())
