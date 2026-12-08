"""Sciences Po : données JSON publiques du site Gatsby (`/fr/page-data/evenements/…/page-data.json`).

La liste (20 événements par page) donne déjà date UTC, salle, adresse, image et crédit. On garde ce qui a lieu
à Paris (adresse parisienne, ou salle « Sciences Po - <adresse> »). Les événements « hors Sciences Po » ou sans lieu
sont relus sur leur propre page-data (une requête) pour trouver une adresse parisienne ; « En ligne » est écarté.
robots.txt demande 10 s entre deux requêtes : on les respecte.
"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get_json, texte, en_paris, fiche, arr_paris, prix_txt, lancer  # noqa: E402

SOURCE = "Sciences Po"
VILLES = ["paris"]
BASE = "https://www.sciencespo.fr"
PAUSE = 10  # Crawl-delay du robots.txt


def _liste():
    noeuds, chemin = [], "/evenements"
    for _ in range(10):
        d = get_json(f"{BASE}/fr/page-data{chemin}/page-data.json")
        noeuds += d["result"]["data"]["events"]["nodes"]
        nxt = (d["result"]["pageContext"].get("pagination") or {}).get("nextPage")
        if not nxt:
            break
        chemin = nxt["path"]
        time.sleep(PAUSE)
    return noeuds


def _lieu_detail(slug):
    """Relit la page-data de l'événement : (texte du lieu, code postal) ou (None, None)."""
    time.sleep(PAUSE)
    d = get_json(f"{BASE}/fr/page-data/evenements/{slug}/page-data.json")
    p = d["result"]["data"]["page"]
    loc = p.get("event_location") or {}
    a = loc.get("event_address") or {}
    if a.get("zip"):
        return f"{a.get('address', '')}", a.get("zip"), loc.get("room"), p
    corps = texte(" ".join(x.get("text") or "" for x in (p.get("content") or []) if isinstance(x, dict)))
    m = re.search(r"(?:Lieu|Location|Adresse)\s*:\s*(.{5,160}?\b(75\d{3})\b[^)]*\)?)", corps)
    if m:
        return m.group(1), m.group(2), None, p
    return None, None, None, p


def collect(debut, fin):
    res = []
    for n in _liste():
        d0 = en_paris(n["start_date"])
        if not (debut <= d0.date() <= fin):
            continue
        if n.get("campus") not in (None, "PARIS"):
            continue
        loc = n.get("event_location") or {}
        salle = (loc.get("room") or "").strip()
        if re.search(r"en ligne|online|webinar", salle, re.I):
            continue
        a = loc.get("event_address") or {}
        adresse, cp = (a.get("address"), a.get("zip")) if a.get("zip") else (None, None)
        if not cp:
            m = re.match(r"Sciences Po\s*-\s*(.+)", salle)
            if m:
                adresse, cp, salle = m.group(1), "75007", "Sciences Po"
        resume = n.get("heading")
        if not cp:
            try:
                adresse, cp, salle2, _p = _lieu_detail(n["slug"])
                salle = salle2 or salle
            except Exception:
                adresse = cp = None
        if not cp or not str(cp).startswith("75"):
            continue  # hors Paris, en ligne ou lieu inconnu
        d1 = en_paris(n["end_date"]) if n.get("end_date") else None
        cover = n.get("cover") or {}
        img = None
        try:
            img = BASE + cover["imageFile"]["childImageSharp"]["gatsbyImageData"]["images"]["fallback"]["src"]
        except (KeyError, TypeError):
            if cover.get("url"):
                img = BASE + cover["url"]
        lieu = "Sciences Po" + (f", {salle}" if salle and salle not in ("Sciences Po", "À l'extérieur de Sciences Po") else "")
        if salle == "À l'extérieur de Sciences Po":
            lieu = None
        res.append(fiche(ville="paris", title=n["title"], day=d0.date().isoformat(), start=d0.strftime("%H:%M"),
                         end=d1.strftime("%H:%M") if d1 and d1.date() == d0.date() else None,
                         lieu=lieu, adresse=adresse, arrondissement=arr_paris(cp),
                         prix=prix_txt(txt=resume), acces="Sur inscription" if n.get("registration") else None,
                         url=f"{BASE}/fr/evenements/{n['slug']}", img=img,
                         credit=cover.get("creator") or SOURCE, source=SOURCE, resume=resume))
    return res


if __name__ == "__main__":
    lancer(globals())
