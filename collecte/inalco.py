"""Inalco : agenda public (HTML Drupal, `/evenements?page=N`), plus la page de l'événement pour l'heure (« 18h-20h »),
l'accès (« Entrée libre », « Sur inscription ») et le mode (« En ligne » seul = écarté).
Les cartes donnent la date (attribut datetime), le lieu et le visuel. On écarte soutenances et HDR.
"""
import html as _html
import os
import re
import sys
import time
import datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, arr_paris, prix_txt, lancer  # noqa: E402

SOURCE = "Inalco"
VILLES = ["paris"]
BASE = "https://www.inalco.fr"
EXCLURE = re.compile(r"soutenance|\bHDR\b|portes ouvertes|inscriptions administratives|forum|salon|concours", re.I)


def _cartes(page_html):
    for art in re.findall(r'<article class="inalco-card[^"]*inalco-card--event"[^>]*>(.*?)</article>', page_html, re.S):
        a = re.search(r'href="(/evenements/[^"]+)"[^>]*>\s*<span role="heading">(.*?)</span>', art, re.S)
        d = re.search(r'<time datetime="(\d{4}-\d\d-\d\d)(?:/(\d{4}-\d\d-\d\d))?"', art)
        if not (a and d):
            continue
        img = re.search(r'<img\s+src="([^"]+)"', art)
        img = _html.unescape(img.group(1)) if img and "placeholder" not in img.group(1) else None
        if img and img.startswith("/"):
            img = BASE + img
        loc = re.search(r'inalco-event-location__content">(.*?)</p>', art, re.S)
        yield {"url": BASE + a.group(1), "titre": texte(a.group(2)), "debut": dt.date.fromisoformat(d.group(1)),
               "fin": dt.date.fromisoformat(d.group(2)) if d.group(2) else None,
               "lieu": texte(loc.group(1)) if loc else "", "img": img}


def _detail(url):
    t = re.sub(r"<(script|style|svg|nav|header|footer)[^>]*>.*?</\1>", " ", get(url), flags=re.S)
    b = _html.unescape(re.sub(r"<[^>]+>", "\n", t))
    b = re.sub(r"\n\s*\n+", "\n", b)
    i = b.find("Paragraphes barre latérale")
    side = b[i:i + 700] if i >= 0 else b
    h = re.search(r"(\d{1,2})h(\d\d)?\s*(?:-|à)\s*(\d{1,2})h(\d\d)?", side) or re.search(r"(\d{1,2})h(\d\d)?", side)
    typ = re.search(r"\nType\n\s*(.+)", side)
    return side, h, (typ.group(1).strip() if typ else "")


def collect(debut, fin):
    res = []
    for page in range(0, 15):
        cartes = list(_cartes(get(BASE + "/evenements", {"page": page} if page else None)))
        if not cartes:
            break
        for c in cartes:
            if c["debut"] > fin or (c["fin"] or c["debut"]) < debut or EXCLURE.search(c["titre"]):
                continue
            jour = max(c["debut"], debut)  # événement sur plusieurs jours déjà commencé : on le montre aujourd'hui
            try:
                side, h, typ = _detail(c["url"])
            except Exception:
                side, h, typ = "", None, ""
            time.sleep(0.5)
            if EXCLURE.search(typ):
                continue
            if re.search(r"\nEn ligne\n", side) and not c["lieu"]:
                continue  # seulement en ligne
            start = f"{int(h.group(1)):02d}:{h.group(2) or '00'}" if h else None
            end = f"{int(h.group(3)):02d}:{h.group(4) or '00'}" if h and h.lastindex and h.lastindex >= 3 and h.group(3) else None
            cp = re.search(r"\b(75\d{3})\b", c["lieu"])
            if c["lieu"] and not cp and re.search(r"\b\d{5}\b", c["lieu"]):
                continue  # hors Paris
            m = re.search(r"\b(\d+(?:\s?(?:bis|ter))?,?\s+(?:rue|boulevard|bd|place|avenue|quai)\b[^,]+?)(?:\s+75\d{3}|,|$)", c["lieu"], re.I)
            lieu = re.split(r",\s*\d|\s*\(", c["lieu"])[0] if c["lieu"] else "Inalco"
            pa = re.search(r"(?:Paris\s*|[-–]\s*)(\d{1,2})\s?(?:e|er|ème)\b", c["lieu"])
            acces = "Entrée libre" if "Entrée libre" in side else ("Sur inscription" if re.search(r"inscription", side, re.I) else None)
            res.append(fiche(ville="paris", title=c["titre"], day=jour.isoformat(), start=start, end=end,
                             lieu=lieu, adresse=re.sub(r"\s*[-–]\s*(Paris\s*)?\d{1,2}\s?(e|er|ème)\)?$", "", m.group(1)) if m else None,
                             arrondissement=arr_paris(cp.group(1)) if cp else (arr_paris(f"750{int(pa.group(1)):02d}") if pa else None),
                             prix=prix_txt(txt=side), acces=acces, url=c["url"], img=c["img"], credit=SOURCE,
                             source=SOURCE, resume=typ or None))
        if min(c["debut"] for c in cartes) > fin:
            break
        time.sleep(0.5)
    return res


if __name__ == "__main__":
    lancer(globals())
