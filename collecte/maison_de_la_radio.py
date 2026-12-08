"""Maison de la Radio et de la Musique : agenda public filtré (HTML Drupal) sur les types « Émission en public »
(1270), « Rencontre » (1272) et « Événement » (1273), paginé (`?page=N`). Le robots.txt demande 10 s entre deux
requêtes : on le respecte, et on ne lit pas les pages des événements (pas de tarif : la plupart des émissions sont
gratuites sur réservation, sans que la liste le dise).

On écarte la musique (« le Live », concerts, comédie musicale), le stand-up et les webinaires en ligne.
"""
import datetime as dt
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer  # noqa: E402

SOURCE = "Maison de la Radio et de la Musique"
VILLES = ["paris"]
BASE = "https://www.maisondelaradioetdelamusique.fr"
PAUSE = 10  # Crawl-delay du robots.txt
EXCLU = re.compile(r"musique live|\ble live\b|concert|r[ée]cital|com[ée]die musicale|stand.?up|webinaire|"
                   r"\bdj\b|chorale|ocora", re.I)


def collect(debut, fin):
    res, vus = [], set()
    for page in range(0, 15):
        params = {"type[]": ["1270", "1272", "1273"], "a-partir": debut.isoformat()}
        if page:
            params["page"] = page
        h = get(BASE + "/agenda", params)
        cartes = re.split(r'<div class="position-relative observable-event h-100" data-date="', h)[1:]
        if not cartes:
            break
        trop_loin = True
        for c in cartes:
            jour = dt.date.fromisoformat(c[:10])
            if jour <= fin:
                trop_loin = False
            if not (debut <= jour <= fin):
                continue
            g = lambda rx: (lambda m: texte(m.group(1)) if m else "")(re.search(rx, c, re.S))  # noqa: E731
            typ, titre = g(r'field_event_type">(.*?)</div>'), g(r"<h2[^>]*>(.*?)</h2>")
            lieu, quand, corps = g(r'class="Small location">(.*?)</div>'), g(r'<div class="Small">(.*?)</div>'), \
                g(r'class="body[^"]*">(.*?)</div>')
            invites = g(r'field_conductor">(.*?)</div>')
            a = re.search(r'href="(/evenement/[^"?]+)(\?s=\d+)?"', c)
            if not (titre and a) or "en ligne" in lieu.lower() or EXCLU.search(titre + " " + corps):
                continue
            heure = re.search(r"(\d\d)h(\d\d)", quand)
            debut_h = f"{heure.group(1)}:{heure.group(2)}" if heure else None
            if (jour, titre, debut_h) in vus:
                continue
            vus.add((jour, titre, debut_h))
            img = re.search(r'<img[^>]+src="([^"]+)"', c)
            salle = lieu.split(" - ", 1)[1] if " - " in lieu else None
            res.append(fiche(ville="paris", title=titre + (f", avec {invites}" if invites else ""),
                             day=jour.isoformat(), start=debut_h,
                             lieu="Maison de la Radio et de la Musique" + (f", {salle}" if salle else ""),
                             adresse="116 avenue du Président-Kennedy", arrondissement="16e",
                             url=BASE + a.group(1) + (a.group(2) or ""),
                             img=BASE + html.unescape(img.group(1)) if img else None, credit=SOURCE, source=SOURCE,
                             resume=" · ".join(x for x in (typ, corps.rstrip("…").strip()) if x) or None))
        if trop_loin or f"page={page + 1}" not in h:
            break
        time.sleep(PAUSE)
    return res


if __name__ == "__main__":
    lancer(globals())
