"""Musée du quai Branly - Jacques Chirac (Paris 7e). La page agenda est remplie en JavaScript : on passe par le
sitemap public (/sitemap.xml, pages /fr/agenda/… modifiées dans les 8 derniers mois), puis chaque page d'événement,
rendue côté serveur : dates et heures (liste « evenement-dates-liste »), catégorie, tarif, salle, visuel et crédit.

On garde rencontres, conférences, colloques, tables rondes, projections (cinéma), lectures, débats, universités
populaires. Pas les spectacles, concerts, visites, ateliers ni les expositions.
"""
import datetime as _dt
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, prix_txt, lancer, PARIS  # noqa: E402

SOURCE = "Musée du quai Branly"
VILLES = ["paris"]
BASE = "https://www.quaibranly.fr"
GARDER = re.compile(r"rencontre|conf[ée]rence|colloque|table ronde|projection|cin[ée]ma|film|lecture|d[ée]bat|"
                    r"universit[ée]|s[ée]minaire|journ[ée]e d'[ée]tude|dialogue|conversation", re.I)
JETER = re.compile(r"spectacle|concert|visite|atelier|exposition|danse|musique|conte", re.I)
MOIS = {"jan": 1, "fév": 2, "fev": 2, "mar": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "aoû": 8, "aou": 8,
        "sep": 9, "oct": 10, "nov": 11, "déc": 12, "dec": 12}


def _urls():
    sm = get(BASE + "/sitemap.xml", timeout=40)
    limite = _dt.datetime.now(PARIS) - _dt.timedelta(days=240)
    for u in re.findall(r"<url>(.*?)</url>", sm, re.S):
        loc = re.search(r"<loc>(.*?)</loc>", u).group(1)
        if "/fr/agenda/" not in loc:
            continue
        lm = re.search(r"<lastmod>(.*?)</lastmod>", u)
        if lm and _dt.datetime.fromisoformat(lm.group(1)) < limite:
            continue
        yield loc.replace("http://", "https://")


def _date(jour, mois, an):
    m = MOIS.get(mois.lower().rstrip(".")[:4]) or MOIS.get(mois.lower().rstrip(".")[:3])
    return _dt.date(int(an), m, int(jour)) if m else None


def collect(debut, fin):
    res = []
    for url in _urls():
        try:
            p = get(url)
        except Exception:
            continue
        time.sleep(0.4)
        titre = re.search(r'<h1 class="hero__title">\s*<span>(.*?)</span>', p, re.S)
        info = re.search(r'class="hero__event-expo-info">(.*?)</div>', p, re.S)
        if not titre or not info:
            continue
        cat = texte(" ".join(re.findall(r"<p>(.*?)</p>", info.group(1), re.S)[1:]))
        titre = texte(titre.group(1))
        if JETER.search(cat) or not (GARDER.search(cat) or GARDER.search(titre)):
            continue
        dates = re.search(r'<ul class="evenement-dates-liste">(.*?)</ul>', p, re.S)
        if not dates:
            continue
        prix = re.search(r'class="bloc-info__prices-title">(.*?)</p>', p, re.S)
        prix = texte(prix.group(1)) if prix else ""
        salle = re.search(r'-vocabulary-lieu-exposition">\s*<p>(.*?)</p>', p, re.S)
        salle = texte(salle.group(1)) if salle else ""
        hero = re.search(r'<div class="hero__media">(.*?)class="bloc-info', p, re.S)
        hero = hero.group(1) if hero else ""
        img = re.search(r'<img [^>]*src="([^"]+)"', hero)
        credit = re.search(r'rgaa-media__copyright-char">[^<]*</span>(.*?)</p>', hero, re.S)
        chapo = re.search(r'class="hero__chapo">(.*?)</p>', p, re.S)
        desc = re.search(r'class="evenement__description__text">(.*?)</p>', p, re.S)
        resume = " ".join(texte(x.group(1)) for x in (chapo, desc) if x) or None
        for li in re.findall(r"<li>(.*?)</li>", dates.group(1), re.S):
            li = texte(li)
            m = re.search(r"(\d{1,2})(?:er)?\s+([a-zéû]+\.?)\s+(\d{4})", li, re.I)
            if not m:
                continue
            d = _date(*m.groups())
            if not d or not (debut <= d <= fin):
                continue
            hh = re.findall(r"(\d{1,2})h(\d{2})", li[m.end():])
            res.append(fiche(ville="paris", title=titre, day=d.isoformat(),
                             start=f"{int(hh[0][0]):02d}:{hh[0][1]}" if hh else None,
                             end=f"{int(hh[1][0]):02d}:{hh[1][1]}" if len(hh) > 1 else None,
                             lieu="Musée du quai Branly" + (f", {salle}" if salle else ""),
                             adresse="37 quai Jacques Chirac", arrondissement="7e",
                             prix=prix_txt(txt=prix), acces="Sur inscription" if "réservation" in prix.lower() else ("Entrée libre" if "limite des places" in prix else None),
                             url=url, img=BASE + img.group(1) if img and img.group(1).startswith("/") else (img.group(1) if img else None),
                             credit=texte(credit.group(1)) if credit else SOURCE,
                             theme="cinema" if re.search(r"cin[ée]ma|projection|film", cat, re.I) else None,
                             source=SOURCE, resume=resume))
    return res


if __name__ == "__main__":
    lancer(globals())
