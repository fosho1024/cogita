"""INSA Lyon : agenda public (HTML, Drupal) https://www.insa-lyon.fr/fr/agenda?page=N, puis la page de chaque
événement retenu (date avec année, heures, lieu, visuel).

Filtre sur le titre : on garde conférences, projections, débats, rencontres ; on écarte soutenances de thèse,
concerts, spectacles, expositions, forums et journées portes ouvertes (la majorité de l'agenda).
"""
import datetime as dt
import os
import re
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer, prix_txt  # noqa: E402

SOURCE = "INSA Lyon"
VILLES = ["lyon"]
BASE = "https://www.insa-lyon.fr"
GARDER = re.compile(r"conf[ée]rence|projection|d[ée]bat|rencontre|table[- ]ronde|midis? d|caf[ée][- ]|lecture|causerie|t[ée]moignage", re.I)
ECARTER = re.compile(r"soutenance|concert|spectacle|exposition|drag|portes ouvertes|journ[ée]e d[ée]couverte|forum|gala|c[ée]r[ée]monie|tournoi", re.I)
MOIS = {"jan": 1, "fév": 2, "fev": 2, "mars": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "août": 8, "aou": 8,
        "sept": 9, "oct": 10, "nov": 11, "déc": 12, "dec": 12}


def arr_lyon(cp):
    m = re.match(r"6900(\d)$", str(cp or ""))
    if not m:
        return None
    n = int(m.group(1))
    return "1er" if n == 1 else f"{n}e"


def _mois(s):
    s = s.lower().rstrip(".")
    for k, v in MOIS.items():
        if s.startswith(k):
            return v
    return None


def collect(debut, fin):
    retenus = []
    for page in range(0, 6):
        h = get(f"{BASE}/fr/agenda", {"page": page} if page else None)
        cartes = re.findall(r'<a class="cell as--event" href="([^"]+)">(.*?)</a>', h, re.S)
        if not cartes:
            break
        trop_loin = False
        for href, bloc in cartes:
            titre = texte((re.search(r"<h3[^>]*>(.*?)</h3>", bloc, re.S) or [None, ""])[1])
            m = re.search(r"(\d{1,2})\s+([A-Za-zéû]+)", texte((re.search(r'h-fz-35[^>]*>(.*?)</span>', bloc, re.S) or [None, ""])[1]))
            if not (titre and m and _mois(m.group(2))):
                continue
            mois = _mois(m.group(2))
            jour = dt.date(debut.year, mois, int(m.group(1)))
            if jour < debut - dt.timedelta(days=150):  # pas d'année dans la liste : janvier vu en décembre = l'an prochain
                jour = jour.replace(year=debut.year + 1)
            if jour > fin:
                trop_loin = True
                continue
            if jour < debut or ECARTER.search(titre) or not GARDER.search(titre):
                continue
            retenus.append((BASE + href, titre))
        if trop_loin:
            break
        time.sleep(1)

    res = []
    for url, titre in retenus:
        time.sleep(1)
        try:
            p = get(url)
        except Exception as e:
            print("  page illisible", url, e, file=sys.stderr)
            continue
        side = p[p.find('class="sidebar-intro"'):]
        side = side[:side.find("Mots-clés")] if "Mots-clés" in side else side[:6000]
        intro = texte(side[:side.find('class="sidebar-box"')])
        md = re.search(r"(\d{1,2})\s+([A-Za-zéû]+)\.?\s+(\d{4})", intro)
        if not (md and _mois(md.group(2))):
            continue
        jour = dt.date(int(md.group(3)), _mois(md.group(2)), int(md.group(1)))
        if not (debut <= jour <= fin):
            continue
        hs = re.findall(r"(\d{1,2}):(\d{2})", intro)
        start = f"{int(hs[0][0]):02d}:{hs[0][1]}" if hs else None
        end = f"{int(hs[1][0]):02d}:{hs[1][1]}" if len(hs) > 1 else None
        boites = [texte(b) for b in re.findall(r'class="sidebar-box">(.*?)</div>\s*</div>\s*</div>', side, re.S)]
        boites = [re.sub(r"https?://\S+", "", b).strip() for b in boites]
        lieu = next((b for b in boites if b and "@" not in b and not b.lower().startswith(("inscri", "tarif"))), None)
        cp = (re.search(r"\b(69\d{3})\b", lieu or "") or [None, None])[1]
        adresse = None
        if lieu:
            m2 = re.match(r"(.*?),\s*(\d.*)$", lieu)
            if m2:
                lieu, adresse = m2.group(1), m2.group(2)
        main = p[p.find("<main"):]
        img = (re.search(r'<img[^>]+src="(/sites/default/files/styles/[^"]+)"', main) or [None, None])[1]
        avant = main[:main.find("sidebar-intro")]
        corps = texte(avant[:avant.rfind("<aside")] if "<aside" in avant else avant)
        if re.search(r"projection|cin[ée]", titre, re.I) and not re.search(
                r"d[ée]bat|rencontre|[ée]change|en pr[ée]sence|pr[ée]sent[ée]e? par|intervenant|discussion", titre + " " + corps, re.I):
            continue  # projection sans personne qui parle
        resume = corps.replace(titre, "", 2).replace("Contactez-nous Nos brochures Paramètres d'accessibilité Accueil Agenda", "").strip()
        res.append(fiche(ville="lyon", title=titre, day=jour.isoformat(), start=start, end=end,
                         lieu=lieu or "INSA Lyon, campus LyonTech-la Doua (Villeurbanne)", adresse=adresse,
                         arrondissement=arr_lyon(cp), prix=prix_txt(txt=texte(side)),
                         acces="Sur inscription" if re.search(r"inscri", texte(side) + resume, re.I) else None,
                         url=url, img=urllib.parse.urljoin(BASE, img) if img else None,
                         credit=SOURCE if img else None, theme=None, source=SOURCE, resume=resume))
    return res


if __name__ == "__main__":
    lancer(globals())
