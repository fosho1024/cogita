"""Louvre : agenda public, données JSON de la page (`__NEXT_DATA__`) filtrées par catégorie
(Conférences 17, Films 14, Événements 59) et par tranches de 7 jours (la page met ~30 s à répondre et tombe en
« Page indisponible » sur 30 jours d'un coup, vu le 08/12/2026), plus la page de chaque événement pour le tarif
et la salle (bloc « Informations générales » : Tarif / Lieu / Horaire(s)).

On garde toutes les conférences ; les films et événements seulement s'ils sont présentés ou suivis d'une
rencontre (en présence, présenté par, débat, conversation…). Pas les nocturnes, concerts, spectacles, visites.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, prix_txt, fiche, lancer  # noqa: E402

SOURCE = "Louvre"
VILLES = ["paris"]
BASE = "https://www.louvre.fr"
PRESENCE = re.compile(r"en pr[ée]sence|pr[ée]sent[ée]e? par|rencontre|d[ée]bat|conversation|dialogue|discussion|"
                      r"table ronde|conf[ée]rence|podcast", re.I)


def _heure(s):
    m = re.match(r"(\d{1,2})h(\d{2})?", s or "")
    return f"{int(m.group(1)):02d}:{m.group(2) or '00'}" if m else None


def _cartes(h):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
    if not m:
        raise RuntimeError("Louvre : pas de __NEXT_DATA__ (page indisponible ?)")
    for comp in json.loads(m.group(1))["props"]["initialState"]["Page"]["apiData"]["components"]:
        if comp.get("id") != "agenda-card-list":
            continue
        for dc in comp["components"][0]["components"][0]["dayContainers"]:
            for k in dc.get("cards") or []:
                yield dc["dateIso"], k


def collect(debut, fin):
    res, vus, pages = [], set(), {}
    d = debut
    while d <= fin:
        f = min(d + dt.timedelta(days=6), fin)
        h = None
        for essai in range(2):
            try:
                h = get(BASE + "/agenda", {"date_from": d.isoformat(), "date_to": f.isoformat(),
                                           "type_event": "17,14,59"}, timeout=90)
                cartes = list(_cartes(h))
                break
            except RuntimeError:
                cartes = []
                time.sleep(10)
        for jour, k in cartes:
            tags = {t.get("label") for t in k.get("tags") or []}
            desc = texte(html.unescape(k.get("description", {}).get("html", "")).replace('<?xml version="1.0" encoding="UTF-8"?>', ""))
            if "Conférences" not in tags and not PRESENCE.search(k["title"] + " " + desc):
                continue
            if re.search(r"nocturne|concert|visite", k["title"], re.I):
                continue
            url = BASE + k["link"]["url"]
            if url in vus:
                continue
            vus.add(url)
            img = (k.get("image") or {}).get("hashes", {}).get("w1080_16_10")
            prix = acces = None
            lieu = "Musée du Louvre"
            try:
                p = get(url)
                x = texte(p)
                info = re.search(r"Informations g[ée]n[ée]rales(.{0,400})", x)
                if info:
                    t = re.search(r"Tarif (.*?)(?: Lieu | Horaire|$)", info.group(1))
                    l = re.search(r"Lieu (.*?)(?: Horaire|$)", info.group(1))
                    if t:
                        if re.search(r"billet d.acc[eè]s", t.group(1), re.I):
                            prix = None  # gratuit mais avec le billet du musée : pas « Gratuit »
                        else:
                            prix = prix_txt(txt=t.group(1))
                        if re.search(r"complet", t.group(1), re.I):
                            acces = "Complet"
                    if l:
                        lieu = f"Musée du Louvre, {l.group(1).strip()}"
            except Exception:
                pass
            time.sleep(0.5)
            res.append(fiche(ville="paris", title=k["title"], day=jour, start=_heure(k.get("start")),
                             end=_heure(k.get("end")), lieu=lieu, adresse="Rue de Rivoli", arrondissement="1er",
                             prix=prix, acces=acces, url=url, img=img, credit=SOURCE, source=SOURCE,
                             theme="cinema" if "Films" in tags else None,
                             resume=re.sub(r"^à \d{1,2}h\d{0,2}\s*", "", desc) or None))
        d = f + dt.timedelta(days=1)
        time.sleep(3)
    return res


if __name__ == "__main__":
    lancer(globals())
