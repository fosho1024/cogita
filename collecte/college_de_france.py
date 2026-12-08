"""Collège de France : page agenda publique (HTML Drupal), paginée, plus og:image de chaque événement.

Tous les types de l'agenda font parler quelqu'un (cours, séminaires, colloques, leçons, conférenciers invités) :
on garde tout. Cours et séminaires sont en accès libre sans inscription dans la limite des places.
"""
import re
import sys
import time
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, og_image, en_paris, fiche, lancer  # noqa: E402

SOURCE = "Collège de France"
VILLES = ["paris"]
BASE = "https://www.college-de-france.fr"
ADRESSE = "11 place Marcelin-Berthelot"


def _cartes(page_html):
    for c in re.split(r'<div class="card-event card-event--default">', page_html)[1:]:
        href = re.search(r'href="(/fr/agenda/[^"]+)"', c)
        tit = re.search(r'card-event__title-decorator"><span>(.*?)</span>', c, re.S)
        if not (href and tit):
            continue
        sp = re.search(r'card-event__main-speaker">(.*?)</div>', c, re.S)
        typ = re.search(r'card-event__type">(.*?)</div>', c, re.S)
        cyc = re.search(r'card-event__cycle">.*?</svg>(.*?)</div>', c, re.S)
        lieu = re.search(r'card-event__place">.*?</svg>(.*?)</div>', c, re.S)
        heures = re.findall(r'<time datetime="([^"]+)" class="datetime">', c)
        jour = re.search(r'<time datetime="([^"]+)" class="smart-date__start', c)
        yield {
            "url": BASE + href.group(1), "titre": texte(tit.group(1)), "orateur": texte(sp.group(1)) if sp else "",
            "type": texte(typ.group(1)) if typ else "", "cycle": texte(cyc.group(1)) if cyc else "",
            "lieu": texte(lieu.group(1)) if lieu else "", "heures": heures, "jour": jour.group(1) if jour else None,
        }


def collect(debut, fin):
    res, vus = [], set()
    for page in range(0, 40):
        h = get(BASE + "/fr/agenda", {"page": page} if page else None)
        cartes = list(_cartes(h))
        if not cartes:
            break
        trop_loin = 0
        for c in cartes:
            if c["heures"]:
                d0 = en_paris(c["heures"][0])
            elif c["jour"]:
                d0 = en_paris(c["jour"])
            else:
                continue
            if d0.date() > fin:
                trop_loin += 1
                continue
            if d0.date() < debut or c["url"] in vus:
                continue
            vus.add(c["url"])
            d1 = en_paris(c["heures"][1]) if len(c["heures"]) > 1 else None
            titre = c["titre"] + (f", {c['orateur']}" if c["orateur"] else "")
            img = None
            try:
                img = og_image(get(c["url"]))
                if img and "logo" in img.lower():
                    img = None
            except Exception:
                pass
            time.sleep(0.3)
            resume = " · ".join(x for x in (c["type"], c["cycle"]) if x) or None
            lieu = c["lieu"] or "Collège de France"
            ext = lieu and "collège de france" not in lieu.lower() and "amphith" not in lieu.lower() and "salle" not in lieu.lower()
            res.append(fiche(ville="paris", title=titre, day=d0.date().isoformat(),
                             start=d0.strftime("%H:%M") if c["heures"] else None,
                             end=d1.strftime("%H:%M") if d1 else None,
                             lieu=lieu if "collège de france" in lieu.lower() or ext else f"Collège de France, {lieu}",
                             adresse=None if ext else ADRESSE, arrondissement=None if ext else "5e",
                             prix="Gratuit", acces="Entrée libre" if c["type"] in ("Cours", "Séminaire") else None, url=c["url"], img=img, credit=SOURCE,
                             source=SOURCE, resume=resume))
        if trop_loin == len(cartes):
            break
        time.sleep(0.5)
    return res


if __name__ == "__main__":
    lancer(globals())
