"""Cinémas Lumière (Terreaux, Bellecour, Fourmi) : pages publiques des séances spéciales et des rendez-vous (HTML).
Chaque bloc <section> donne l'affiche, « Jeudi 10 décembre à 20h30 au Lumière Bellecour », la mention
« Séance présentée / animée par… » et le lien du film. On garde les blocs où quelqu'un parle.
Adresses lues sur /infos-pratiques-acces le 08/12/2026."""
import re
import sys
import time
import datetime as dt

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _commun import get, texte, fiche, lancer

SOURCE = "Cinémas Lumière"
VILLES = ["lyon"]
BASE = "https://www.cinemas-lumiere.com/"
PAGES = ["evenement", "avant-premieres", "rendez-vous-avant-premiere-du-lundi", "rendez-vous-rendez-vous-du-doc",
         "rendez-vous-club-de-la-fourmi", "rendez-vous-midnight-movie"]
SALLES = {"terreaux": ("Cinéma Lumière Terreaux", "40 rue du Président Édouard Herriot", "1er"),
          "bellecour": ("Cinéma Lumière Bellecour", "12 rue de la Barre", "2e"),
          "fourmi": ("Cinéma Lumière Fourmi", "68 rue Pierre Corneille", "3e")}
MOIS = {m: i + 1 for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
PARLE = re.compile(r"pr[ée]sent[ée]e|anim[ée]e par|en pr[ée]sence|rencontre|d[ée]bat|discussion|[ée]change|conf[ée]rence|suivie? d", re.I)


def collect(debut, fin):
    res = []
    for p in PAGES:
        try:
            h = get(BASE + p)
        except RuntimeError:
            continue
        time.sleep(1)
        for sec in re.findall(r"<section[^>]*>(.*?)</section>", h, re.S):
            t = texte(sec)
            m = re.search(r"(\d{1,2})(?:er)? (%s) à (\d{1,2})h(\d{2})? au Lumière (\w+)" % "|".join(MOIS), t, re.I)
            if not m or m.group(5).lower() not in SALLES:
                continue
            mois = MOIS[m.group(2).lower()]
            jour = dt.date(debut.year if mois >= debut.month else debut.year + 1, mois, int(m.group(1)))
            if not (debut <= jour <= fin):
                continue
            entete = t[m.end():m.end() + 250]
            if not PARLE.search(entete) or re.search(r"quiz", entete, re.I):
                continue
            film = re.search(r'<a [^>]*href="((?:https://www.cinemas-lumiere.com)?/film/[^"]+)"[^>]*>(.*?)</a>', sec, re.S)
            if not film:
                continue
            titre = texte(film.group(2)).strip("  ")
            img = re.search(r'<img\s+src="([^"]+)"', sec)
            lieu, adr, arr = SALLES[m.group(5).lower()]
            res.append(fiche(ville="lyon", title=titre, day=jour.isoformat(), start=f"{int(m.group(3)):02d}:{m.group(4) or '00'}",
                             lieu=lieu, adresse=adr, arrondissement=arr, url=BASE.rstrip("/") + film.group(1) if film.group(1).startswith("/") else film.group(1),
                             img=img.group(1) if img else None, credit=SOURCE, source=SOURCE, theme="cinema",
                             resume=t[m.end():][:250]))
    return res


if __name__ == "__main__":
    lancer(globals())
