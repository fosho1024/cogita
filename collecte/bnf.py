"""BnF : page agenda publique (HTML Drupal) filtrée sur Colloques, Conférences, Projections, Rencontres,
puis la page de chaque événement (heure, salle, adresse, tarif, image). Le flux RSS de l'agenda n'a pas de dates.

Un événement à plusieurs dates (« Prochaine date : … ») donne une seule fiche, à sa prochaine date.
"""
import datetime as dt
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, og_image, prix_txt, fiche, lancer  # noqa: E402

SOURCE = "BnF"
VILLES = ["paris"]
BASE = "https://www.bnf.fr"
# Colloques, Conférences, Projections, Rencontres
FILTRE = [("quoi[]", q) for q in ("2584", "2585", "2587", "2640")]
MOIS = {"janv": 1, "févr": 2, "fevr": 2, "mars": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "août": 8,
        "aout": 8, "sept": 9, "oct": 10, "nov": 11, "déc": 12, "dec": 12}
THEMES = {"Projections": "cinema"}


def _date(s):
    m = re.search(r"(\d{1,2})\s+([a-zéèû]+)\.?\s+(\d{4})", s or "", re.I)
    if not m:
        return None
    mo = m.group(2).lower()
    mois = next((v for k, v in MOIS.items() if mo.startswith(k)), None)
    return dt.date(int(m.group(3)), mois, int(m.group(1))) if mois else None


def _heures(s):
    hs = re.findall(r"(\d{1,2})\s*h\s*(\d{2})?", s or "")
    f = lambda h: f"{int(h[0]):02d}:{h[1] or '00'}"
    return (f(hs[0]) if hs else None), (f(hs[1]) if len(hs) > 1 else None)


def _lignes(page):
    b = re.sub(r"<(script|style|svg)[^>]*>.*?</\1>", "", page, flags=re.S)
    s = html.unescape(re.sub(r"<[^>]+>", "\n", b))
    return [x.strip() for x in s.split("\n") if x.strip()]


def collect(debut, fin):
    res, vus = [], set()
    for p in range(0, 10):
        h = get(BASE + "/fr/agenda", FILTRE + ([("page", p)] if p else []))
        cartes = re.split(r'<article class="agenda-card">', h)[1:]
        if not cartes:
            break
        for c in cartes:
            a = re.search(r'<h3[^>]*>\s*<a href="(/fr/agenda/[^"]+)">(.*?)</a>', c, re.S)
            d = re.search(r'under_liner">\s*([^<]+?)\s*<', c)
            if not a or not d:
                continue
            jour = _date(d.group(1))
            if not jour or not (debut <= jour <= fin) or a.group(1) in vus:
                continue
            vus.add(a.group(1))
            tags = [texte(x) for x in re.findall(r'etiquette_rectangular[^>]*>(.*?)</a>', c, re.S)]
            img_liste = re.search(r'<img class="img-responsive" src="([^"]+)"', c)
            url = BASE + a.group(1)
            try:
                page = get(url)
            except Exception:
                continue
            time.sleep(0.4)
            L = _lignes(page)
            # bloc pratique : à partir de « Il est recommandé… » ou de la ligne « Adresse »
            i_adr = next((i for i, x in enumerate(L) if x == "Adresse"), None)
            bloc = L[max(0, (i_adr or 0) - 12):(i_adr or 0) + 4] if i_adr else []
            hl = next((x for x in L if re.match(r"^\d{1,2}\s*h", x)), None)
            start, end = _heures(hl)
            adresse = arr = None
            salle = None
            if i_adr:
                adr = " ".join(L[i_adr + 1:i_adr + 3])
                m = re.search(r"Paris\s*(\d{1,2})", adr)
                arr = (("1er" if m.group(1) == "1" else m.group(1) + "e") if m else None)
                adresse = re.split(r"\s*[–-]\s*Paris", L[i_adr + 1])[0]
                salle = next((x.lstrip("- ").strip() for x in bloc if x.startswith("- ")), None)
            site = tags[1] if len(tags) > 1 else None
            lieu = "BnF " + site if site and not site.startswith("Biblioth") else (site or "BnF")
            if salle:
                lieu += ", " + salle
            infos = " ".join(bloc)
            prix = "Gratuit" if re.search(r"entrée (gratuite|libre)", infos, re.I) else prix_txt(txt=infos)
            acces = "Complet" if any(x.startswith("COMPLET") for x in L) else (
                "Sur inscription" if re.search(r"inscription|réservation obligatoire", infos, re.I) else
                "Entrée libre" if re.search(r"entrée libre|sans réservation", infos, re.I) else None)
            if tags and tags[0] == "Projections" and not re.search(
                    r"en présence|débat|rencontre|présentée? par|discussion|échange",
                    " ".join(x for x in L[:i_adr or len(L)] if len(x) > 40), re.I):
                continue  # projection sans intervenant
            img = og_image(page) or (BASE + html.unescape(img_liste.group(1)) if img_liste else None)
            cap = re.search(r'legende-img-expo">(.*?)</span>', page, re.S)
            credit = texte(cap.group(1)).split(" - ")[-1].strip(" -") if cap else SOURCE
            desc = re.search(r'<meta name="description" content="([^"]*)"', page)
            res.append(fiche(ville="paris", title=texte(a.group(2)), day=jour.isoformat(), start=start, end=end,
                             lieu=lieu, adresse=adresse, arrondissement=arr, prix=prix, acces=acces, url=url,
                             img=img, credit=credit or SOURCE, theme=THEMES.get(tags[0] if tags else ""),
                             source=SOURCE, resume=html.unescape(desc.group(1)) if desc else None))
        if f"page={p + 1}" not in h:
            break
        time.sleep(0.5)
    return res


if __name__ == "__main__":
    lancer(globals())
