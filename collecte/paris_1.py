"""Université Paris 1 Panthéon-Sorbonne : agenda public (HTML Drupal, `?page=N`), plus la page de l'événement
pour le lieu (« Lieu : … »). Les cartes donnent date, heures, catégorie et visuel. On écarte expositions et ateliers.
Chaque carte a aussi un .ics, mais sans lieu : la page de l'événement suffit (1 requête).
"""
import html as _html
import os
import re
import sys
import time
import datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, arr_paris, prix_txt, lancer  # noqa: E402

SOURCE = "Université Paris 1 Panthéon-Sorbonne"
VILLES = ["paris"]
BASE = "https://www.pantheonsorbonne.fr"
MOIS = {m: i + 1 for i, m in enumerate(
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
EXCLURE = re.compile(r"exposition|atelier|soutenance|forum|salon|webinaire|action solidaire|bourse aux livres", re.I)


def _cartes(page_html):
    for art in re.findall(r'<article[^>]+class="event[^"]*"[^>]*>(.*?)</article>', page_html, re.S):
        a = re.search(r'<h2 class="title[^"]*">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', art, re.S)
        d = re.search(r'date-day-entry">(.*?)</span>', art)
        if not (a and d):
            continue
        m = re.search(r"(\d{1,2})\s+([a-zéû]+)\s+(\d{4})", texte(d.group(1)), re.I)
        if not m or m.group(2).lower() not in MOIS:
            continue
        h1 = re.search(r'start_hour">\s*de\s*(\d{1,2})h(\d\d)?', art)
        h2 = re.search(r'end_hour">\s*à\s*(\d{1,2})h(\d\d)?', art)
        img = re.search(r'<img[^>]+src="(/sites/default/files/[^"]+)"', art)
        cat = re.search(r'categ-style">(.*?)</div>', art, re.S)
        url = a.group(1) if a.group(1).startswith("http") else BASE + a.group(1)
        yield {"url": url, "titre": texte(a.group(2)), "cat": texte(cat.group(1)) if cat else "",
               "jour": dt.date(int(m.group(3)), MOIS[m.group(2).lower()], int(m.group(1))),
               "start": f"{int(h1.group(1)):02d}:{h1.group(2) or '00'}" if h1 else None,
               "end": f"{int(h2.group(1)):02d}:{h2.group(2) or '00'}" if h2 else None,
               "img": BASE + _html.unescape(img.group(1)) if img else None}


def _lieu(url):
    b = texte(re.sub(r"<(nav|header|footer)[^>]*>.*?</\1>", " ", get(url), flags=re.S))
    m = re.search(r"Lieu\s*:\s*(.{4,250}?)\s*(?:Consulter l'itinéraire|Inscription|Ajouter à mon calendrier|$)", b)
    lieu = m.group(1).strip() if m else None
    i = b.find("Date de l")
    return lieu, b[i:i + 1500] if i >= 0 else ""


def collect(debut, fin):
    res = []
    for page in range(0, 20):
        cartes = list(_cartes(get(BASE + "/evenements", {"page": page} if page else None)))
        if not cartes:
            break
        for c in cartes:
            if not (debut <= c["jour"] <= fin) or EXCLURE.search(c["cat"]):
                continue
            lieu, corps = None, ""
            try:
                lieu, corps = _lieu(c["url"])
            except Exception:
                pass
            time.sleep(0.5)
            if lieu and re.search(r"\ben ligne\b|zoom|visio", lieu, re.I) and not re.search(r"75\d{3}", lieu):
                continue
            cp = re.search(r"\b(75\d{3})\b", lieu or "")
            pa = re.search(r"Paris\s*(\d{1,2})(?:e|er|ème)\b", lieu or "")
            if lieu and not cp and re.search(r"\b(9[1-5]\d{3}|7[78]\d{3})\b", lieu):
                continue  # hors Paris (Aubervilliers, etc.)
            adresse = None
            if lieu:
                m = re.search(r"\b(\d+(?:\s?(?:bis|ter))?,?\s+(?:rue|boulevard|bd|place|avenue|quai|impasse)\b[^,;]+)", lieu, re.I)
                adresse = re.sub(r"\s*\b75\d{3}\b.*", "", m.group(1)).strip(" ,") if m else None
            res.append(fiche(ville="paris", title=c["titre"], day=c["jour"].isoformat(), start=c["start"], end=c["end"],
                             lieu=lieu, adresse=adresse, arrondissement=arr_paris(cp.group(1)) if cp else (arr_paris(f"750{int(pa.group(1)):02d}") if pa else None),
                             prix=prix_txt(txt=corps), acces="Sur inscription" if re.search(r"inscription obligatoire|sur inscription", corps, re.I) else None,
                             url=c["url"], img=c["img"], credit=SOURCE, source=SOURCE, resume=c["cat"] or None))
        if min(c["jour"] for c in cartes) > fin:
            break
        time.sleep(0.5)
    return res


if __name__ == "__main__":
    lancer(globals())
