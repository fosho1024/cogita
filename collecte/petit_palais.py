"""Petit Palais : agenda public filtré par type et par dates (HTML Drupal :
`?date=AAAA-MM-JJ&date_end=…&type=<id>`), plus la page de chaque événement pour le tarif et l'image.

Types gardés : Conférence (96), Rencontre (97), Lecture (116), Colloque (102), Journée d'études (100).
"""
import datetime as dt
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, og_image, prix_txt, fiche, lancer  # noqa: E402

SOURCE = "Petit Palais"
VILLES = ["paris"]
BASE = "https://www.petitpalais.paris.fr"
TYPES = {"96": "Conférence", "97": "Rencontre", "116": "Lecture", "102": "Colloque", "100": "Journée d'études"}


def _heure(s):
    m = re.fullmatch(r"(\d{1,2})h(\d{2})?", s.strip())
    return f"{int(m.group(1)):02d}:{m.group(2) or '00'}" if m else None


def collect(debut, fin):
    res, vus = [], set()
    for ty in TYPES:
        for page in range(0, 10):
            params = {"date": debut.isoformat(), "date_end": fin.isoformat(), "type": ty}
            if page:
                params["page"] = page
            h = get(BASE + "/decouvrir-la-programmation/agenda", params)
            time.sleep(1)
            jours = re.split(r'<time class="h3 d-block" datetime="', h)[1:]
            n = 0
            for bloc in jours:
                jour = dt.date.fromisoformat(bloc[:10])
                for c in re.split(r'<div class="card card-inline">', bloc)[1:]:
                    a = re.search(r'href="(/decouvrir-la-programmation/agenda/[^"]+)"', c)
                    ti = re.search(r'card-title">(.*?)</h3>', c, re.S)
                    if not (a and ti):
                        continue
                    n += 1
                    url = BASE + a.group(1).replace("&amp;", "&")
                    if url in vus or not (debut <= jour <= fin):
                        continue
                    vus.add(url)
                    metas = [texte(x) for x in re.findall(r'<li class="d-flex[^>]*>(.*?)</li>', c, re.S)]
                    heure = next((_heure(m) for m in metas if _heure(m)), None)
                    img = prix = None
                    resume = None
                    try:
                        p = get(url)
                        x = texte(p[p.find("<main"):])
                        t = re.search(r"Tarifs?\s*(.{0,120})", x.split("Informations pratiques", 1)[-1])
                        if t:
                            plein = re.search(r"Plein tarif\s*:\s*([\d,]+\s*€)", t.group(1))
                            prix = prix_txt(txt=plein.group(1)) if plein else prix_txt(txt=t.group(1))
                        elif re.search(r"gratuit|entr[ée]e libre", x, re.I):
                            prix = "Gratuit"
                        img = og_image(p)
                        dsc = re.search(r'<meta name="description" content="([^"]+)"', p)
                        resume = dsc.group(1) if dsc else None
                    except Exception:
                        pass
                    time.sleep(0.5)
                    res.append(fiche(ville="paris", title=texte(ti.group(1)), day=jour.isoformat(), start=heure,
                                     lieu="Petit Palais", adresse="Avenue Winston-Churchill", arrondissement="8e",
                                     prix=prix, url=url, img=img, credit=SOURCE, source=SOURCE,
                                     resume=f"{TYPES[ty]} · {resume}" if resume else TYPES[ty]))
            if not n or f"page={page + 1}" not in h:
                break
    return res


if __name__ == "__main__":
    lancer(globals())
