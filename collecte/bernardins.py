"""Collège des Bernardins (Paris 5e) : page agenda publique (HTML Webflow, tous les événements sur une page), puis la
page de chaque événement gardé : données schema.org Event (JSON-LD : heures en UTC, image) et tarifs lus dans le texte.

On garde conférences et débats, colloques et journées d'étude, ciné-club. Pas les concerts, expositions, visites,
activités en famille ni les soirées (prière, Noël des enfants).
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, en_paris, fiche, prix_txt, lancer  # noqa: E402

SOURCE = "Collège des Bernardins"
VILLES = ["paris"]
BASE = "https://www.collegedesbernardins.fr"
GARDER = {"conférence", "colloque-journée d'étude", "cinéma"}
THEME = {"cinéma": "cinema"}


def _cartes(h):
    for c in h.split('class="item-agenda')[1:]:
        u = re.search(r'href="(/agenda/[^"]+)"', c)
        vig = re.search(r'tag-vignette-agenda-v2[^"]*">([^<]*)<', c)
        tit = re.search(r'<h2[^>]*>(.*?)</h2>', c, re.S)
        if not (u and vig and tit):
            continue
        etats = [e for inv, e in re.findall(r'class="tag-complet( w-condition-invisible)?">([^<]*)<', c) if not inv]
        img = re.search(r'<img src="([^"]+)"', c)
        yield {"url": BASE + u.group(1), "type": texte(vig.group(1)), "titre": texte(tit.group(1)), "etats": etats,
               "img": img.group(1) if img else None}


def _prix(txt):
    """Un tarif en euros l'emporte sur « gratuité pour les étudiants… » (prix_txt lit « gratuit » en premier)."""
    if re.search(r"\d\s*(?:€|euros?)", txt or ""):
        return prix_txt(txt=re.sub(r"gratuit\w*|entr[ée]e libre|\bfree\b", " ", txt, flags=re.I))
    return prix_txt(txt=txt)


def collect(debut, fin):
    res = []
    for c in _cartes(get(BASE + "/agenda")):
        if c["type"] not in GARDER or "ANNULÉ" in c["etats"]:
            continue
        try:
            p = get(c["url"])
        except Exception:
            continue
        time.sleep(0.4)
        ev = None
        for bloc in re.findall(r'<script type="application/ld\+json">(.*?)</script>', p, re.S):
            try:
                d = json.loads(bloc)
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("@type") == "Event":
                ev = d
        if not ev or not ev.get("startDate"):
            continue
        s = en_paris(ev["startDate"])
        e = en_paris(ev["endDate"]) if ev.get("endDate") else None
        if not (debut <= s.date() <= fin):
            continue
        corps = texte(p)
        # Les tarifs suivent la 2e mention des horaires (« de à 19:30 à 21:00 Tarif plein : 12€ … »).
        heures = list(re.finditer(r"\d\d:\d\d à \d\d:\d\d", corps))
        bloc_prix = corps[heures[-1].end():heures[-1].end() + 300].split("\u200d")[0] if heures else ""
        prix = _prix(bloc_prix)
        if not prix:  # colloques : autre mise en page, on lit après la dernière mention du titre
            i = corps.rfind(c["titre"][:40])
            bloc_prix = corps[i:i + 700] if i >= 0 else ""
            prix = _prix(bloc_prix)
        loc = ev.get("location") or {}
        adr = loc.get("address") or {}
        acces = "Complet" if "COMPLET" in c["etats"] else ("Sur inscription" if re.search(
            r"inscription|réservation obligatoire|billet", bloc_prix, re.I) else None)
        res.append(fiche(ville="paris", title=c["titre"], day=s.date().isoformat(), start=s.strftime("%H:%M"),
                         end=e.strftime("%H:%M") if e and e.date() == s.date() else None,
                         lieu=loc.get("name") or SOURCE, adresse=adr.get("streetAddress") or "20 rue de Poissy",
                         arrondissement="5e" if str(adr.get("postalCode", "75005")) == "75005" else None,
                         prix=prix, acces=acces, url=c["url"], img=ev.get("image") or c["img"], credit=SOURCE,
                         theme=THEME.get(c["type"]), source=SOURCE, resume=ev.get("description")))
    return res


if __name__ == "__main__":
    lancer(globals())
