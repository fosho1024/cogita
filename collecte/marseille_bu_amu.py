"""Bibliothèques universitaires d'Aix-Marseille Université : agenda culturel (causeries, conférences, rencontres).

Méthode : flux iCal public LibCal « Agenda culturel des BU » (`univ-amu.libcal.com/ical_subscribe.php?src=p&cid=8791`),
filtré sur les BU de Marseille et sur ce qui fait parler quelqu'un (expositions, visites, ateliers créatifs, jeux,
tricot écartés). Visuel : og:image de la page LibCal de l'événement (1 requête par événement gardé).
robots.txt de LibCal : Crawl-delay 10 → pause de 10 s entre deux requêtes.
Le programme culturel imprimé (PDF) n'est pas lu.
"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _commun import fiche, get, ics, lancer, og_image, prix_txt  # noqa: E402

SOURCE = "BU Aix-Marseille Université"
VILLES = ["marseille"]
FLUX = "https://univ-amu.libcal.com/ical_subscribe.php?src=p&cid=8791"
MARSEILLE = re.compile(r"saint-charles|st-charles|m[ée]decine|odonto|timone|luminy|ch[âa]teau-gombert|bernard du bois|"
                       r"canebi[èe]re|pharo|colbert|marseille", re.I)
AILLEURS = re.compile(r"\b(aix|fenouill[èe]res|schuman|montperrin|gap|digne|avignon|arles|aubagne|la ciotat|salon)\b", re.I)
PARLE = re.compile(r"causerie|conf[ée]rence|rencontre|d[ée]bat|table ronde|parlons|lecture|pop philo|philo|"
                   r"discussion|conversation|projection-d[ée]bat|t[ée]moignage", re.I)
EXCLURE = re.compile(r"exposition|visite|tricot|loup garou|couronne|escape|jeu|chess|[ée]checs|zotero|formation|"
                     r"m[ée]diation animale|atelier d.[ée]criture|tarpin zen", re.I)


def collect(debut, fin):
    fiches = []
    for ev in ics(get(FLUX)):
        s = ev["start"]
        if not debut <= s.date() <= fin:
            continue
        titre, lieu = ev["summary"], ev.get("location") or ""
        quoi = titre + " " + lieu
        if AILLEURS.search(quoi) or not MARSEILLE.search(quoi):
            continue
        if EXCLURE.search(titre) or not PARLE.search(titre + " " + (ev.get("description") or "")[:300]):
            continue
        desc = ev.get("description") or ""
        img = None
        if ev.get("url"):
            time.sleep(10)
            try:
                img = og_image(get(ev["url"]))
            except RuntimeError:
                pass
        e = ev.get("end")
        fiches.append(fiche(ville="marseille", title=titre, day=s.date().isoformat(),
                            start=None if ev.get("allday") else s.strftime("%H:%M"),
                            end=e.strftime("%H:%M") if e and not ev.get("allday") else None,
                            lieu=lieu or None, adresse=None, arrondissement=None,
                            prix=prix_txt(txt=desc) or ("Gratuit" if re.search(r"entr[ée]e libre", desc, re.I) else None),
                            acces="Sur inscription" if re.search(r"sur inscription|inscription obligatoire", desc, re.I)
                            else ("Entrée libre" if re.search(r"entr[ée]e libre", desc, re.I) else None),
                            url=ev.get("url"), img=img, credit="BU Aix-Marseille Université", source=SOURCE,
                            resume=desc))
    return fiches


if __name__ == "__main__":
    lancer(globals())
