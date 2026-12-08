"""Jeu de Paume : page agenda publique filtrée (HTML WordPress ; le type « événement » n'est pas dans wp-json).

- Cours & conférences + Événements (Paris) : rencontres librairie, tables rondes, cours. On écarte concerts,
  visites et ateliers.
- Cinéma (Paris), par tranches de 6 jours (la page s'arrête à 20 résultats) : seulement les séances spéciales,
  et avant-premières dont la page annonce un intervenant (en présence, rencontre, débat…).
Tarif : non lu (les pages citent des prix de livres, pas le billet).
"""
import datetime as dt
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer  # noqa: E402

SOURCE = "Jeu de Paume"
VILLES = ["paris"]
BASE = "https://jeudepaume.org/agenda/"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
EXCLU = re.compile(r"concert|visite|atelier|famille|enfant", re.I)
PRESENCE = re.compile(r"en pr[ée]sence|rencontre avec|suivie? d.un (?:d[ée]bat|[ée]change|discussion)|pr[ée]sent[ée]e? par|"
                      r"discussion|table ronde|dialogue avec|conversation", re.I)


def _items(h):
    for g in re.split(r'<div class="agenda-date-group">', h)[1:]:
        for li in re.findall(r'<li class="grid-item.*?</li>', g, re.S):
            url = re.search(r'href="([^"]+)"', li)
            tag = re.search(r'class="e__tag">(.*?)</p>', li, re.S)
            label = re.search(r'class="cat-cine">(.*?)</div>', li, re.S)
            tit = re.search(r'class="e__title">(.*?)</h3>', li, re.S)
            st = re.search(r'class="e__subtitle">(.*?)</p>', li, re.S)
            txt = re.search(r'class="e__text">(.*?)</p>', li, re.S)
            img = re.search(r'<img[^>]+src="([^"]+)"', li)
            if not (url and tit and txt):
                continue
            t = texte(txt.group(1))
            m = re.search(r"(\d{1,2}) (\S+) (\d{4}) • (\d\d:\d\d)", t)
            if not m or m.group(2).lower() not in MOIS:
                continue
            jour = dt.date(int(m.group(3)), MOIS.index(m.group(2).lower()) + 1, int(m.group(1)))
            yield {"url": url.group(1), "tag": texte(tag.group(1)) if tag else "",
                   "label": texte(label.group(1)) if label else "", "titre": texte(tit.group(1)),
                   "sous": texte(st.group(1)) if st else "",
                   "jour": jour, "heure": m.group(4), "lieu": texte(t[m.end():]),
                   "img": html.unescape(img.group(1)) if img else None, "texte": t}


def _fiche(it, resume=None):
    titre = it["titre"]
    if titre.startswith("Avec ") and it["sous"]:
        titre = f"{it['sous']}, {titre[0].lower()}{titre[1:]}"
    elif it["sous"]:
        titre = f"{titre} : {it['sous']}"
    if titre.startswith("Cycle") and it["tag"]:
        titre = f"{it['tag']}, {titre}"
    return fiche(ville="paris", title=titre, day=it["jour"].isoformat(), start=it["heure"],
                 lieu="Jeu de Paume", adresse="1 place de la Concorde, jardin des Tuileries", arrondissement="8e",
                 url=it["url"], img=it["img"], credit=SOURCE, source=SOURCE, resume=resume or it["tag"] or None)


def collect(debut, fin):
    res, vus = [], set()
    h = get(BASE, {"type[]": ["cours-conferences", "evenement"], "lieu[]": "jeu-de-paume-paris"})
    for it in _items(h):
        if not (debut <= it["jour"] <= fin) or EXCLU.search(it["tag"] + " " + it["titre"]):
            continue
        if (it["jour"], it["url"]) in vus:
            continue
        vus.add((it["jour"], it["url"]))
        res.append(_fiche(it))
    # cinéma : séances avec intervenant
    vues_pages = {}
    d = debut
    while d <= fin:
        f = min(d + dt.timedelta(days=5), fin)
        time.sleep(1)
        h = get(BASE, {"type[]": "cinema", "lieu[]": "jeu-de-paume-paris", "event_date_range": f"{d},{f}"})
        for it in _items(h):
            if not (debut <= it["jour"] <= fin) or (it["jour"], it["url"]) in vus:
                continue
            if not re.search(r"sp[ée]ciale|avant-premi|rencontre|d[ée]bat", it["label"], re.I):
                continue
            if it["url"] not in vues_pages:
                try:
                    p = get(it["url"])
                    x = texte(p[p.find("<main"):p.find("</main>")])
                    vues_pages[it["url"]] = x.split("Synopsis")[0]
                except Exception:
                    vues_pages[it["url"]] = ""
                time.sleep(0.5)
            m = PRESENCE.search(vues_pages[it["url"]])
            if not m:
                continue
            # « Samedi 28 novembre : séance suivie d'un échange » : seulement ce jour-là
            avant = vues_pages[it["url"]][max(0, m.start() - 60):m.start()]
            dj = re.findall(r"(\d{1,2}) (" + "|".join(MOIS) + r")\s*:", avant, re.I)
            if dj and (int(dj[-1][0]), MOIS.index(dj[-1][1].lower()) + 1) != (it["jour"].day, it["jour"].month):
                continue
            vus.add((it["jour"], it["url"]))
            phrase = re.split(r"(?<=[.!])\s|S[ée]ance sp[ée]ciale|R[ée]server", vues_pages[it["url"]][m.start():])[0]
            res.append(_fiche(it, resume=f"{it['label'] or 'Cinéma'} · {phrase[0].upper()}{phrase[1:]}"))
        d = f + dt.timedelta(days=1)
    return res


if __name__ == "__main__":
    lancer(globals())
