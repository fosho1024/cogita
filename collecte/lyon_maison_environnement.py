"""Maison de l'Environnement de la Métropole de Lyon : agenda public par mois (HTML, WordPress)
https://www.maison-environnement.fr/agenda/?current_month=AAAA-MM-01. Chaque carte porte un bloc JSON-LD
schema.org Event (nom, description, startDate en heure locale), la commune (« Lyon 6 ») et une étiquette
(« Suivre une conférence », « Découvrir la biodiversité »…). On ouvre la page des événements retenus pour l'adresse
(ligne « 📍 ») et l'heure de fin. Pas de visuel propre aux événements (og:image générique du site) : img None.

Gardés : étiquette « conférence » ou titre en rencontre, conférence, débat, table ronde, ciné-débat ;
écartés : webinaires et visioconférences, ateliers, fresques, chantiers et plantations.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer, prix_txt  # noqa: E402

SOURCE = "Maison de l'Environnement (Lyon)"
VILLES = ["lyon"]
AGENDA = "https://www.maison-environnement.fr/agenda/"
GARDER = re.compile(r"conf[ée]rence|rencontre|d[ée]bat|table[- ]ronde|cin[ée][- ]d[ée]bat|projection|causerie", re.I)
ECARTER = re.compile(r"webinaire|visioconf|atelier|fresque|chantier|plantation|balade|sortie nature|march[ée]", re.I)


def _mois(debut, fin):
    d = debut.replace(day=1)
    while d <= fin:
        yield d
        d = (d + dt.timedelta(days=32)).replace(day=1)


def collect(debut, fin):
    cartes = {}
    for m in _mois(debut, fin):
        for page in range(1, 10):
            url_page = AGENDA + (f"page/{page}/" if page > 1 else "")
            h = get(url_page, {"current_month": m.isoformat()})
            for ld, url, carte in re.findall(
                    r'<script type="application/ld\+json">([^<]*)</script>\s*<a href="([^"]+)" class="c-agenda-card(.*?)</a>', h, re.S):
                try:
                    d = json.loads(ld)
                except Exception:
                    continue
                if d.get("@type") == "Event":
                    cartes.setdefault(url, (d, carte))
            time.sleep(1)
            if f"/agenda/page/{page + 1}/" not in h:
                break

    res = []
    for url, (d, carte) in cartes.items():
        try:
            s = dt.datetime.fromisoformat(d["startDate"])
        except (KeyError, ValueError):
            continue
        if not (debut <= s.date() <= fin):
            continue
        titre = html.unescape(d.get("name", "")).strip()
        desc = html.unescape(d.get("description", ""))
        tag = texte((re.search(r'c-agenda-card__tag">.*?<span>(.*?)</span>', carte, re.S) or [None, ""])[1])
        commune = texte((re.search(r'c-icon-text">.*?<span>(.*?)</span>', carte, re.S) or [None, ""])[1])
        if ECARTER.search(titre + " " + desc + " " + commune) or not (GARDER.search(tag) or GARDER.search(titre)):
            continue
        time.sleep(1)
        end = adresse = acces = prix = None
        lieu = commune or None
        try:
            t = texte(get(url))
            m = re.search(r"de (\d{1,2})h(\d{2})? à (\d{1,2})h(\d{2})?", t)
            if m:
                end = f"{int(m.group(3)):02d}:{m.group(4) or '00'}"
            m = re.search(r"📍\s*([^📆📝]{5,120}?)(?: 📝| 📆| Ce site| $)", t)
            if m:
                brut = m.group(1).strip()
                m2 = re.match(r"(.*?)[ ,]*(\d+(?:bis|ter)? (?:rue|avenue|av\.|bd|boulevard|place|quai|cours|chemin|montée|impasse|allée)\b.*)$", brut, re.I)
                if m2:
                    lieu, adresse = (m2.group(1).strip(" ,") or commune or None), m2.group(2).strip()
                else:
                    lieu = brut
            mp = re.search(r"\bPrix (Gratuit|[\d,]+ ?€(?: à [\d,]+ ?€)?)", t)
            prix = prix_txt(txt=mp.group(1)) if mp else None
            if re.search(r"inscription obligatoire|sur inscription", t, re.I):
                acces = "Sur inscription"
        except Exception as e:
            print("  page illisible", url, e, file=sys.stderr)
        n = re.search(r"Lyon (\d{1,2})(?:e|er)?\b", commune + " " + (adresse or "")) or re.search(r"\b6900(\d)\b", adresse or "")
        arr = ("1er" if n.group(1) == "1" else f"{int(n.group(1))}e") if n else None
        if not arr and "Maison de l" in (commune + (lieu or "")):
            arr = "7e"
            adresse = adresse or "14 avenue Tony Garnier, 69007 Lyon"
        res.append(fiche(ville="lyon", title=titre, day=s.date().isoformat(), start=s.strftime("%H:%M"), end=end,
                         lieu=lieu, adresse=adresse, arrondissement=arr, prix=prix or prix_txt(txt=desc), acces=acces,
                         url=url, img=None, credit=None, theme=None, source=SOURCE, resume=desc))
    return res


if __name__ == "__main__":
    lancer(globals())
