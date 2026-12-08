"""Cinéma Alhambra (Marseille 16e) : événements (séances en présence d'invités, ciné-débats).

Méthode : API WordPress publique (`/wp-json/wp/v2/evenement`, type de contenu « événement ») pour la liste des
événements modifiés depuis 4 mois, puis une requête par page d'événement pour la date de séance, écrite en clair
(« Jeudi 3 décembre à 18h15 »), et le visuel. On garde ceux qui annoncent une présence, un débat ou une rencontre.
robots.txt : seul /wp-admin/ est interdit.
"""
import datetime as dt
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _commun import fiche, get, get_json, lancer, texte  # noqa: E402

SOURCE = "Cinéma Alhambra"
VILLES = ["marseille"]
API = "https://www.alhambracine.com/wp-json/wp/v2/evenement"
MOIS = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"])}
PARLE = re.compile(r"en pr[ée]sence|d[ée]bat|rencontre|discussion|[ée]change|conf[ée]rence|pr[ée]sentation du livre|"
                   r"table ronde", re.I)


def collect(debut, fin):
    depuis = (debut - dt.timedelta(days=120)).isoformat() + "T00:00:00"
    evs = get_json(API, {"per_page": 50, "modified_after": depuis, "_fields": "link,title,excerpt"})
    fiches = []
    for e in evs:
        resume = texte(e["excerpt"]["rendered"]).replace("[…]", "").strip()
        time.sleep(1.5)
        try:
            h = get(e["link"])
        except RuntimeError as err:
            print("  saut :", err)
            continue
        corps = h[h.find("Consulter le programme"):] if "Consulter le programme" in h else h
        t = texte(corps)
        m = re.search(r"(?:(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\s+)?(\d{1,2})(?:er)?\s+(" + "|".join(MOIS)
                      + r")(?:\s+(\d{4}))?\s+à\s+(\d{1,2})h(\d{2})?", t, re.I)
        if not m:
            continue
        mois = MOIS[m.group(2).lower()]
        an = int(m.group(3)) if m.group(3) else (debut.year if mois >= debut.month - 1 else debut.year + 1)
        try:
            jour = dt.date(an, mois, int(m.group(1)))
        except ValueError:
            continue
        if not debut <= jour <= fin or not PARLE.search(t[:3000]):
            continue
        titre = texte(e["title"]["rendered"])
        pres = re.search(r"(?:S[ée]ance )?en pr[ée]sence (d[^.|]{5,140})", t, re.I)
        if pres:
            titre = f"« {titre} », en présence {pres.group(1).strip().rstrip(',')}"
        img = re.search(r'src="(https://www\.alhambracine\.com/wp-content/uploads/(?!2019/07/logo)[^"]+)"', h)
        fiches.append(fiche(ville="marseille", title=titre, day=jour.isoformat(),
                            start=f"{int(m.group(4)):02d}:{m.group(5) or '00'}", lieu="Cinéma Alhambra",
                            adresse="2 rue du Cinéma", arrondissement="16e", prix=None, acces=None, url=e["link"],
                            img=img.group(1) if img else None, credit=SOURCE, source=SOURCE, resume=resume or None))
    return fiches


if __name__ == "__main__":
    lancer(globals())
