"""Polygone étoilé (Film Flamme, 1 rue François Massabo, Marseille 2e) : projections présentées par les cinéastes.

Méthode : page HTML /projections/ (articles du plus récent au plus ancien : titre, date « 04/12/2026 19:00 »,
visuel), 1re et 2e page. Les Nuits étoilées (films amenés par leurs auteur·es), la Semaine asymétrique (débat avec
les cinéastes) et les cartes blanches sont gardées ; le Cinébrouille (ciné-club des enfants) est écarté.
Le flux RSS /projections/feed/ ne donne que la date de publication, pas celle de la séance.
robots.txt : rien d'interdit.
"""
import datetime as dt
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _commun import fiche, get, lancer, texte  # noqa: E402

SOURCE = "Polygone étoilé"
VILLES = ["marseille"]
BASE = "https://www.polygone-etoile.com/projections/"


def collect(debut, fin):
    fiches = []
    for url in (BASE, BASE + "page/2/"):
        h = get(url)
        adr = re.search(r"(\d+ rue Fran[çc]ois Massabo)", h)
        for art in re.split(r"<article ", h)[1:]:
            t = re.search(r'<h2 class="entry-title"[^>]*><a href="([^"]+)"[^>]*>(.*?)</a>', art, re.S)
            d = re.search(r'<div class="date">\s*(\d\d)/(\d\d)/(\d{4})\s+(\d\d:\d\d)?', art)
            if not t or not d:
                continue
            jour = dt.date(int(d.group(3)), int(d.group(2)), int(d.group(1)))
            titre = texte(t.group(2))
            if not debut <= jour <= fin or re.search(r"cin[ée]brouille", titre + " " + art[:400], re.I) \
                    or re.search(r"\b(à Paris|en Italie|Bologne|Beyrouth)\b", titre):  # hors les murs, hors Marseille
                continue
            img = re.search(r'<img[^>]+src="([^"]+)"', art)
            resume = re.search(r'<div class="entry-summary"[^>]*>(.*?)</div>', art, re.S)
            fiches.append(fiche(ville="marseille", title=titre, day=jour.isoformat(), start=d.group(4),
                                lieu="Polygone étoilé", adresse=adr.group(1) if adr else "1 rue François Massabo",
                                arrondissement="2e", prix="Gratuit" if re.search(r"entr[ée]e libre", h, re.I) else None,
                                acces=None, url=t.group(1), img=img.group(1) if img else None, credit=SOURCE,
                                source=SOURCE, resume=texte(resume.group(1)).replace("Lire la suite", "").strip()
                                if resume else None))
        time.sleep(1.5)
    return fiches


if __name__ == "__main__":
    lancer(globals())
