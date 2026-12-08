"""Centre Pompidou (fermé pour travaux, programme hors les murs) : recherche publique des événements à venir
(HTML, 20 cartes par page, triées par date), puis la page de chaque événement retenu (heure, adresse, tarif, image).

Gardés : rencontres, conférences, colloques, débats, lectures, projections suivies d'une rencontre, à Paris,
à date unique (les cycles « Jusqu'au … » sont des conteneurs, leurs séances ont leur propre fiche).
Beaucoup de rencontres Bpi apparaissent aussi ici : le dédoublonnage se fait au traitement.
"""
import datetime as dt
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, og_image, prix_txt, arr_paris, fiche, lancer  # noqa: E402

SOURCE = "Centre Pompidou"
VILLES = ["paris"]
BASE = "https://www.centrepompidou.fr"
RECHERCHE = BASE + "/fr/recherche/evenements"
TYPES = re.compile(r"rencontre|conférence|colloque|débat|lecture|masterclass|séminaire|cours|table ronde|dialogue", re.I)
MOIS = {"janv": 1, "févr": 2, "mars": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "août": 8, "sept": 9,
        "oct": 10, "nov": 11, "déc": 12}


def _date(s):
    m = re.fullmatch(r"\W*(\d{1,2})(?:\s*-\s*\W*\d{1,2})?\s+([a-zéû]+)\.?\s+(\d{4})", s.strip())
    if not m:
        return None
    mois = next((v for k, v in MOIS.items() if m.group(2).lower().startswith(k)), None)
    return dt.date(int(m.group(3)), mois, int(m.group(1))) if mois else None


def _lignes(page):
    b = re.sub(r"<(script|style|svg)[^>]*>.*?</\1>", "", page, flags=re.S)
    return [x.strip().strip("\x00") for x in html.unescape(re.sub(r"<[^>]+>", "\n", b)).split("\n") if x.strip()]


def collect(debut, fin):
    res, vus = [], set()
    for p in range(1, 15):
        h = get(RECHERCHE, {"statusEvent": "ongoingAndComing", "sort": "dateDebutAsc", "display": "Grid", "page": p})
        cartes = re.findall(r'data-place="([^"]*)">\s*<a class="card-link" href="([^"]+)".*?event-type">\s*(.*?)\s*'
                            r'</div>.*?event-title">\s*(.*?)\s*</p>.*?dateEvenement">(.*?)</span>', h, re.S)
        if not cartes:
            break
        for place, href, typ, titre, quand in cartes:
            typ, place = texte(typ), texte(place)
            jour = _date(texte(quand))
            if not jour or not (debut <= jour <= fin) or "Paris" not in place or not TYPES.search(typ):
                continue
            if href in vus:
                continue
            vus.add(href)
            url = BASE + href
            try:
                page = get(url)
            except RuntimeError:
                continue
            time.sleep(0.4)
            L = _lignes(page)
            io = L.index("Où") if "Où" in L else None
            iq = L.index("Quand") if "Quand" in L else None
            lieu = adresse = arr = None
            if io is not None:
                lieu = re.sub(r",\s*Paris$", "", L[io + 1])
                cp = next((x for x in L[io + 2:io + 5] if re.match(r"750\d\d", x)), None)
                arr = arr_paris(cp)
                adresse = L[io + 2] if cp and L[io + 2] != cp else None
            start = end = None
            if iq is not None:
                hm = re.findall(r"(\d{1,2})h(\d{2})?", " ".join(L[iq + 1:iq + 3]))
                f = lambda x: f"{int(x[0]):02d}:{x[1] or '00'}"
                start = f(hm[0]) if hm else None
                end = f(hm[1]) if len(hm) > 1 else None
            # tarif : lignes juste avant « Où »
            zone = " ".join(L[max(0, (io or 0) - 4):io or 0])
            prix = prix_txt(txt=zone)
            acces = "Complet" if re.search(r"\bcomplet\b", zone, re.I) else (
                "Sur inscription" if re.search(r"inscription|réservation obligatoire", zone, re.I) else None)
            credit = next((x for x in L[(iq or 0):(iq or 0) + 25] if x.startswith("©")), None)
            img = og_image(page)
            desc = re.search(r'<meta name="description" content="([^"]*)"', page)
            res.append(fiche(ville="paris", title=texte(titre), day=jour.isoformat(), start=start, end=end,
                             lieu=lieu or place.replace(", Paris", ""), adresse=adresse, arrondissement=arr,
                             prix=prix, acces=acces, url=url, img=img, credit=credit or SOURCE,
                             theme="cinema" if "projection" in typ.lower() else None, source=SOURCE,
                             resume=html.unescape(desc.group(1)) if desc else None))
        time.sleep(0.5)
        if len(cartes) < 20:
            break
    return res


if __name__ == "__main__":
    lancer(globals())
