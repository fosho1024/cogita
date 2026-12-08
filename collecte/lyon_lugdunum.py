"""Lugdunum, musée et théâtres romains (Lyon 5e) : agenda public (HTML, Ibexa)
https://lugdunum.grandlyon.com/fr/pages-hors-menu/agenda?page=N (6 cartes par page, triées par date), puis la page
de l'événement retenu pour l'heure (« De 15h00 à 16h00 »), le tarif et l'accès.

Chaque carte porte une étiquette (« Conférence », « Visite commentée », « Atelier »…) et le visuel : on garde les
conférences, rencontres, tables rondes, lectures et projections ; visites commentées et ateliers écartés.
"""
import datetime as dt
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer, prix_txt  # noqa: E402

SOURCE = "Lugdunum, musée et théâtres romains"
VILLES = ["lyon"]
BASE = "https://lugdunum.grandlyon.com"
AGENDA = BASE + "/fr/pages-hors-menu/agenda"
TAG_OK = re.compile(r"conf[ée]rence|rencontre|table[- ]ronde|lecture|projection|d[ée]bat|cours|colloque", re.I)
MOIS = {"janv": 1, "févr": 2, "mars": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "août": 8, "sept": 9,
        "oct": 10, "nov": 11, "déc": 12}


def _h(s):
    m = re.match(r"(\d{1,2})h(\d{2})?", s or "")
    return f"{int(m.group(1)):02d}:{m.group(2) or '00'}" if m else None


def collect(debut, fin):
    retenus = []
    for page in range(1, 15):
        h = get(AGENDA, {"page": page} if page > 1 else None)
        cartes = h.split('<div class="wrapper-eventItem">')[1:]
        if not cartes:
            break
        trop_loin = False
        for b in cartes:
            tag = texte((re.search(r'event-tag">(.*?)</span>', b, re.S) or [None, ""])[1])
            md = re.search(r'wrapper-eventDate[^>]*>\s*<span[^>]*>(\d{1,2}) ([a-zéû]+)\.? (\d{4})', b)
            href = (re.search(r'href="(/fr/pages-hors-menu/agenda/evenements/[^"]+)"', b) or [None, None])[1]
            if not (md and href and md.group(2) in MOIS):
                continue
            jour = dt.date(int(md.group(3)), MOIS[md.group(2)], int(md.group(1)))
            if jour > fin:
                trop_loin = True
                continue
            if jour < debut or not TAG_OK.search(tag):
                continue
            titre = texte((re.search(r'ibexa_string-field"\s*>(.*?)</span>', b, re.S) or [None, ""])[1])
            img = (re.search(r'<img src="([^"]+)"', b) or [None, None])[1]
            chapo = texte((re.search(r'wrapper-eventCaption">.*?<p[^>]*>(.*?)</p>', b, re.S) or [None, ""])[1])
            retenus.append((BASE + href, titre, jour, img, chapo))
        if trop_loin or f"page={page + 1}" not in h:
            break
        time.sleep(1)

    res = []
    for url, titre, jour, img, chapo in retenus:
        time.sleep(1)
        start = end = None
        prix = acces = None
        try:
            t = texte(get(url))
            m = re.search(r"De (\d{1,2}h\d{2}) à (\d{1,2}h\d{2})", t) or re.search(r"[ÀA] (\d{1,2}h\d{2})()", t)
            if m:
                start, end = _h(m.group(1)), _h(m.group(2))
            tarif = (re.search(r"Tarif (.{0,60}?) (?:Lugdunum|Avec|Informations)", t) or [None, ""])[1]
            prix = prix_txt(txt=tarif) if tarif else None
            if re.search(r"Sans r[ée]servation", t):
                acces = "Entrée libre"
            elif re.search(r"R[ée]servation obligatoire|Sur r[ée]servation", t):
                acces = "Sur inscription"
            if re.search(r"\bcomplet\b", t, re.I):
                acces = "Complet"
        except Exception as e:
            print("  page illisible", url, e, file=sys.stderr)
        res.append(fiche(ville="lyon", title=titre, day=jour.isoformat(), start=start, end=end,
                         lieu="Lugdunum, musée et théâtres romains", adresse="17 rue Cléberg, 69005 Lyon",
                         arrondissement="5e", prix=prix, acces=acces, url=url, img=img,
                         credit=SOURCE if img else None, theme="histoire", source=SOURCE,
                         resume=chapo.rstrip(".") + "…" if chapo.endswith("...") else chapo))
    return res


if __name__ == "__main__":
    lancer(globals())
