"""Maison de la Poésie : liste du programme par mois (`/programme/?mois=AAAAMM`, HTML WordPress), plus la page de
chaque événement pour le tarif. L'API wp-json expose les événements mais sans leurs dates (vu le 08/12/2026), et le
flux RSS `programme/feed/` ne donne que les 10 dernières publications.

Tout le programme est fait de lectures, rencontres et performances littéraires : on garde tout sauf un concert seul.
"""
import datetime as dt
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, og_image, prix_txt, fiche, lancer  # noqa: E402

SOURCE = "Maison de la Poésie"
VILLES = ["paris"]
BASE = "https://maisondelapoesieparis.com"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()


def _jour(s):
    m = re.search(r"(\d+)\s+(\S+)\s+(\d{4})", s)
    if not m or m.group(2) not in MOIS:
        return None
    return dt.date(int(m.group(3)), MOIS.index(m.group(2)) + 1, int(m.group(1)))


def _heure(s):
    m = re.match(r"(\d{1,2})h(\d{2})?", s or "")
    return f"{int(m.group(1)):02d}:{m.group(2) or '00'}" if m else None


def collect(debut, fin):
    res, vus = [], set()
    mois, d = [], debut.replace(day=1)
    while d <= fin:
        mois.append(d)
        d = (d + dt.timedelta(days=32)).replace(day=1)
    for m in mois:
        h = get(f"{BASE}/programme/", {"mois": f"{m.year}{m.month:02d}"})
        time.sleep(1)
        for a in re.findall(r'<article id="event-\d+"(.*?)</article>', h, re.S):
            lien = re.search(r'class="entry-title"><a href="([^"]+)"[^>]*>(.*?)</a>', a, re.S)
            dj = re.search(r'datetime-date ">(.*?)<', a)
            if not (lien and dj):
                continue
            jour = _jour(texte(dj.group(1)))
            if not jour or not (debut <= jour <= fin):
                continue
            url, titre = lien.group(1), texte(lien.group(2))
            if (jour, url) in vus:
                continue
            vus.add((jour, url))
            cat = re.search(r'class="category">(.*?)</div>', a, re.S)
            cat = texte(cat.group(1)) if cat else ""
            if cat.lower() == "concert":
                continue
            hr = re.search(r'datetime-time ">(.*?)<', a)
            sous = re.search(r'class="subtitle">(.*?)</div>', a, re.S)
            img = re.search(r'<img[^>]+src="([^"]+)"', a)
            img = html.unescape(img.group(1)) if img else None
            prix = acces = None
            try:
                p = get(url)
                x = texte(p)
                t = re.search(r"tarif\s*:\s*(.{0,80})", x, re.I)
                if t:
                    prix = prix_txt(txt=t.group(1).split("Réserver")[0])
                elif re.search(r"entr[ée]e libre|gratuit", x, re.I):
                    prix = "Gratuit"
                if re.search(r"\bcomplet\b", x[:3000] if t is None else x[t.start():t.start() + 200], re.I):
                    acces = "Complet"
                grand = og_image(p)
                if grand and "logo" not in grand.lower():
                    img = grand
            except Exception:
                pass
            time.sleep(0.5)
            resume = " · ".join(v for v in (cat, texte(sous.group(1)) if sous else "") if v) or None
            res.append(fiche(ville="paris", title=titre, day=jour.isoformat(), start=_heure(hr.group(1)) if hr else None,
                             lieu="Maison de la Poésie", adresse="Passage Molière, 157 rue Saint-Martin",
                             arrondissement="3e", prix=prix, acces=acces, url=url, img=img, credit=SOURCE,
                             theme="litterature", source=SOURCE, resume=resume))
    return res


if __name__ == "__main__":
    lancer(globals())
