"""Musée de l'Homme (MNHN, Paris 16e) : page agenda publique (HTML Drupal, paginée ?page=N), puis la page de chaque
rencontre ou conférence : données schema.org Event (JSON-LD : date, image, crédit photo) et rubriques « Horaires »
et « Tarifs » du texte.

On garde les catégories Rencontre, Conférence, Colloque, Projection, Débat. Pas les ateliers, animations, visites.
"""
import datetime as _dt
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, prix_txt, lancer  # noqa: E402

SOURCE = "Musée de l'Homme"
VILLES = ["paris"]
BASE = "https://www.museedelhomme.fr"
GARDER = re.compile(r"rencontre|conf[ée]rence|colloque|projection|d[ée]bat|table ronde", re.I)
MOIS = {m: i + 1 for i, m in enumerate(("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"))}
JOUR = r"(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\s+(\d{1,2})(?:er)?\s+(" + "|".join(MOIS) + r")\s+(\d{4})"


def _h(s):
    """'19h' → '19:00', '14h30' → '14:30'."""
    m = re.match(r"(\d{1,2})\s*h\s*(\d{2})?", s)
    return f"{int(m.group(1)):02d}:{m.group(2) or '00'}" if m else None


def _cartes(h):
    for c in h.split('<div class="views-row">')[1:]:
        a = re.search(r'<h3 class="mt-tuile__title">\s*<a href="(/fr/[^"]+)">(.*?)</a>', c, re.S)
        cat = re.search(r'class="mt-tuile-category">(.*?)</p>', c, re.S)
        if a:
            yield {"url": BASE + a.group(1), "titre": texte(a.group(2)), "cat": texte(cat.group(1)) if cat else ""}


def collect(debut, fin):
    cartes, vus = [], set()
    for page in range(0, 15):
        lot = [c for c in _cartes(get(BASE + "/fr/agenda", {"page": page} if page else None)) if c["url"] not in vus]
        if not lot:
            break
        for c in lot:
            vus.add(c["url"])
            cartes.append(c)
        time.sleep(0.5)
    res = []
    for c in cartes:
        if not GARDER.search(c["cat"]):
            continue
        try:
            p = get(c["url"])
        except Exception:
            continue
        time.sleep(0.4)
        ev, credit = {}, None
        for bloc in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', p, re.S):
            try:
                d = json.loads(bloc)
            except ValueError:
                continue
            for x in d.get("@graph", [d]):
                if x.get("@type") == "Event":
                    ev = x
                elif x.get("@type") == "ImageObject" and x.get("copyrightNotice"):
                    credit = x["copyrightNotice"]
        corps = texte(p.split("<main", 1)[-1])
        horaires = re.search(r"Horaires\s+(.*?)\s+(?:Publics|Accès|Tarifs|Lieu)\b", corps)
        horaires = horaires.group(1) if horaires else ""
        tarifs = re.search(r"Tarifs\s+(.{0,300})", corps)
        tarifs = tarifs.group(1) if tarifs else ""
        court = re.split(r"Acheter|Plus de détails|Réserver", tarifs)[0]
        prix = prix_txt(txt=court)
        if not prix and re.search(r"inclus dans le billet", court, re.I):
            m = re.search(r"Tarif plein.{0,80}", corps)  # rencontre comprise dans le billet d'entrée du musée
            prix = prix_txt(txt=m.group(0)) if m else None
        acces = "Entrée libre" if re.search(r"entrée libre", court, re.I) else (
            "Sur inscription" if re.search(r"r[ée]servation|sur inscription", court, re.I) else None)
        img = (ev.get("image") or {}).get("url") if isinstance(ev.get("image"), dict) else ev.get("image")
        # Une ligne par date dans « Horaires » : « Lundi 14 décembre 2026 À 19h - Durée : 1h30 »
        dates = list(re.finditer(JOUR, horaires, re.I))
        if not dates and ev.get("startDate"):
            d0 = _dt.date.fromisoformat(ev["startDate"][:10])
            dates = [(d0, horaires)]
        else:
            dates = [(_dt.date(int(m.group(3)), MOIS[m.group(2).lower()], int(m.group(1))),
                      horaires[m.end():dates[i + 1].start() if i + 1 < len(dates) else None]) for i, m in enumerate(dates)]
        for d, suite in dates:
            if not (debut <= d <= fin):
                continue
            hh = re.search(r"(?:À|à|De|de)\s+(\d{1,2}\s*h\s*\d{0,2})(?:\s*(?:à|-)\s*(\d{1,2}\s*h\s*\d{0,2}))?", suite)
            start = _h(hh.group(1)) if hh else None
            end = _h(hh.group(2)) if hh and hh.group(2) else None
            dur = re.search(r"Durée\s*:\s*(\d{1,2})\s*h\s*(\d{2})?", suite)
            if start and not end and dur:
                t0 = _dt.datetime.combine(d, _dt.time(int(start[:2]), int(start[3:])))
                end = (t0 + _dt.timedelta(hours=int(dur.group(1)), minutes=int(dur.group(2) or 0))).strftime("%H:%M")
            res.append(fiche(ville="paris", title=c["titre"], day=d.isoformat(), start=start, end=end,
                             lieu="Musée de l'Homme", adresse="17 place du Trocadéro", arrondissement="16e",
                             prix=prix, acces=acces, url=c["url"], img=img, credit=credit or SOURCE, source=SOURCE,
                             resume=ev.get("description")))
    return res


if __name__ == "__main__":
    lancer(globals())
