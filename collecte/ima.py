"""Institut du monde arabe : pages agenda publiques (HTML Drupal : agenda général, « Rencontres et débats »,
« Littérature et poésie »), plus la page de chaque événement gardé pour l'horaire, le tarif, la salle et l'image
(bloc « Infos pratiques » : Dates & horaires / Billets / Lieu).

On garde les rencontres, débats, présentations d'ouvrage, rencontres poétiques et lectures, et dans les autres
rubriques ce dont le titre dit conférence, rencontre, débat, table ronde. Pas les concerts, ateliers, visites.
"""
import datetime as dt
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, og_image, prix_txt, fiche, lancer  # noqa: E402

SOURCE = "Institut du monde arabe"
VILLES = ["paris"]
BASE = "https://www.imarabe.org"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
RUBRIQUES = ("rencontres-et-debats", "litterature-et-poesie")
PAROLE = re.compile(r"conf[ée]rence|rencontre|d[ée]bat|table.ronde|pr[ée]sentation d.ouvrage|lecture|dialogue|"
                    r"colloque|s[ée]minaire|entretien|cin[ée].d[ée]bat", re.I)
EXCLU = re.compile(r"concert|atelier|visite|\bstage|famille|\bcontes?\b|spectacle de|musical|\bdj\b", re.I)
DATE = re.compile(r"(\d{1,2})(?:er)? (" + "|".join(MOIS) + r")(?: (\d{4}))?(?: (?:à|de) (\d{1,2})h(\d{2})?)?(?: à (\d{1,2})h(\d{2})?)?", re.I)


def _date(m, debut):
    """Date d'un match DATE ; sans année (« Jeudi 10 décembre à 19h »), l'année qui la place après `debut`."""
    mois, j = MOIS.index(m.group(2).lower()) + 1, int(m.group(1))
    if m.group(3):
        return dt.date(int(m.group(3)), mois, j)
    d = dt.date(debut.year, mois, j)
    return d if d >= debut - dt.timedelta(days=60) else dt.date(debut.year + 1, mois, j)


def _cartes(h):
    for c in re.split(r'<div class="card card-default', h)[1:]:
        a = re.search(r'<h3>\s*<a href="(/fr/agenda/([^/"]+)/[^"]+)">(.*?)</a>', c, re.S)
        if a:
            img = re.search(r'<img src="([^"]+)"', c)
            d = re.search(r'class="dates">(.*?)</div>', c, re.S)
            yield (a.group(1), a.group(2), texte(a.group(3)), (BASE + html.unescape(img.group(1)) if img else None),
                   texte(d.group(1)) if d else "")


def collect(debut, fin):
    cartes = {}
    for chemin in ("/fr/agenda",) + tuple(f"/fr/agenda/{r}" for r in RUBRIQUES):
        for url, rub, titre, img, dates in _cartes(get(BASE + chemin)):
            cartes.setdefault(url, (rub, titre, img, dates))
        time.sleep(1)
    res = []
    for url, (rub, titre, img, dates) in cartes.items():
        if EXCLU.search(titre):
            continue
        jours = [_date(m, debut) for m in DATE.finditer(dates)]
        if jours and (min(jours) > fin or max(jours) < debut):
            continue
        if rub not in RUBRIQUES and not PAROLE.search(titre):
            continue
        try:
            p = get(BASE + url)
        except Exception:
            continue
        time.sleep(0.5)
        x = texte(p[p.find("<main"):])
        info = re.search(r"Dates & horaires(.*?)(?:Billets(.*?))?(?:Lieu(.*?))?(?:Je r[ée]serve|Autres [ée]v[ée]nements|$)",
                         x, re.S)
        if not info:
            continue
        quand, billets, lieu = info.group(1), info.group(2) or "", (info.group(3) or "").split("Accessibilit")[0].strip()
        grand = og_image(p)
        if grand and "logo" not in grand.lower():
            img = grand
        desc = re.search(r'<meta name="description" content="([^"]+)"', p)
        prix = prix_txt(txt=billets) or ("Gratuit" if re.search(r"gratuit", billets, re.I) else None)
        acces = "Complet" if re.search(r"complet", billets, re.I) else (
            "Sur inscription" if re.search(r"r[ée]servation|inscription", billets, re.I) else None)
        for m in DATE.finditer(quand):
            jour = _date(m, debut)
            if not (debut <= jour <= fin):
                continue
            res.append(fiche(ville="paris", title=titre, day=jour.isoformat(),
                             start=f"{int(m.group(4)):02d}:{m.group(5) or '00'}" if m.group(4) else None,
                             end=f"{int(m.group(6)):02d}:{m.group(7) or '00'}" if m.group(6) else None,
                             lieu=f"Institut du monde arabe, {lieu[0].lower()}{lieu[1:]}" if lieu else "Institut du monde arabe",
                             adresse="1 rue des Fossés-Saint-Bernard", arrondissement="5e", prix=prix, acces=acces,
                             url=BASE + url, img=img, credit=SOURCE, source=SOURCE,
                             theme="litterature" if rub == "litterature-et-poesie" else None,
                             resume=html.unescape(desc.group(1)) if desc else None))
    return res


if __name__ == "__main__":
    lancer(globals())
