"""Sciences Po Lyon : page agenda (WordPress + Modern Events Calendar) qui porte un bloc JSON-LD schema.org Event
par événement, puis la page de chaque événement retenu pour l'heure exacte et le type.

Piège : les heures du JSON-LD de MEC sont décalées (heure locale + décalage UTC ajouté : 19:00+01:00 pour un
événement affiché « 18h00 - 20h00 »). On lit donc l'heure sur la page (« Heure 18h00 - 20h00 »), et à défaut on
retire le décalage. Pas de visuel d'événement sur le site (logos seulement) : img None.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer, og_image, prix_txt  # noqa: E402

SOURCE = "Sciences Po Lyon"
VILLES = ["lyon"]
AGENDA = "https://www.sciencespo-lyon.fr/agenda/"
GARDER = re.compile(r"conf[ée]rence|d[ée]bat|table[- ]ronde|rencontre|cycle|projection|s[ée]minaire public|colloque|lecture", re.I)
ECARTER = re.compile(r"salon|journ[ée]e de l.enseignement|JES\b|portes ouvertes|concours|webinaire d.information", re.I)


def arr_lyon(cp):
    m = re.match(r"6900(\d)$", str(cp or ""))
    if not m:
        return None
    n = int(m.group(1))
    return "1er" if n == 1 else f"{n}e"


def _h(s):
    m = re.match(r"(\d{1,2})\s*h\s*(\d{2})?", s.strip())
    return f"{int(m.group(1)):02d}:{m.group(2) or '00'}" if m else None


def collect(debut, fin):
    h = get(AGENDA)
    evs = []
    for b in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', h, re.S):
        try:
            d = json.loads(b)
        except Exception:
            continue
        if d.get("@type") != "Event":
            continue
        sd = d.get("startDate", "")
        try:
            jour = dt.date.fromisoformat(sd[:10])
        except ValueError:
            continue
        if debut <= jour <= fin:
            evs.append(d)

    res = []
    for d in evs:
        url = d.get("url") or (d.get("offers") or {}).get("url")
        titre = html.unescape(d.get("name", ""))
        desc = html.unescape(d.get("description") or "")
        loc = d.get("location") or {}
        time.sleep(1)
        try:
            p = get(url)
            t = texte(p)
        except Exception:
            p, t = "", ""
        typ = (re.search(r"Type d'événement (.{0,40}?) Lieu", t) or [None, ""])[1]
        if ECARTER.search(titre) or not (GARDER.search(typ) or GARDER.search(titre) or GARDER.search(desc[:300])):
            continue
        start = end = None
        m = re.search(r"Heure (\d{1,2}h\d{0,2})\s*-\s*(\d{1,2}h\d{0,2})", t)
        if m:
            start, end = _h(m.group(1)), _h(m.group(2))
        elif "T" in d.get("startDate", ""):  # repli : on retire le décalage ajouté par MEC
            s = dt.datetime.fromisoformat(d["startDate"])
            start = (s - s.utcoffset()).strftime("%H:%M")
        adresse = (loc.get("address") or "").rstrip(".") or "14 avenue Berthelot, 69007 Lyon"
        cp = (re.search(r"\b(69\d{3})\b", adresse) or [None, None])[1]
        lieu = loc.get("name") or "Sciences Po Lyon"
        if "Sciences Po" not in lieu and lieu.lower().startswith(("amphi", "salle")):
            lieu = f"Sciences Po Lyon, {lieu}"
        # le prix « 0 » de MEC est la valeur par défaut, pas une preuve de gratuité : on lit la description
        prix = prix_txt(txt=desc)
        acces = "Sur inscription" if re.search(r"inscri", desc, re.I) else None
        img = d.get("image") or (og_image(p) if p else None)
        if img and "logo" in img.lower():
            img = None
        res.append(fiche(ville="lyon", title=titre, day=d["startDate"][:10], start=start, end=end, lieu=lieu,
                         adresse=adresse, arrondissement=arr_lyon(cp), prix=prix, acces=acces, url=url,
                         img=img or None, credit=SOURCE if img else None, theme=None, source=SOURCE, resume=desc))
    return res


if __name__ == "__main__":
    lancer(globals())
