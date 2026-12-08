"""Musée Guimet : page agenda publique (HTML Drupal, vue « hub_event_future »), plus la page de chaque événement
gardé pour le tarif et l'image.

On garde les conférences (« Une heure, une œuvre », « Actualité de la recherche »), colloques et rencontres
littéraires, et les séances de cinéma datées d'un seul jour. Les festivals de cinéma sur plusieurs jours
(Kinotayo, Allers-Retours) ne sont pas découpés par séance : leur page mêle titres et crédits sans balisage.
"""
import datetime as dt
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, og_image, prix_txt, fiche, lancer  # noqa: E402

SOURCE = "Musée Guimet"
VILLES = ["paris"]
BASE = "https://www.guimet.fr"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
GARDE = re.compile(r"colloque|rencontre|conf[ée]rence|une heure, une [œo]e?uvre|actualit[ée] de la recherche|"
                   r"litt[ée]rature|cin[ée]ma|d[ée]bat|lecture", re.I)
DATE = re.compile(r"(\d{1,2})(?:er)? (" + "|".join(MOIS) + r") (\d{4}) (?:à|de)\s*(\d{1,2})h(\d{2})?(?: à (\d{1,2})h(\d{2})?)?", re.I)


def collect(debut, fin):
    h = get(BASE + "/fr/agenda")
    v = h[h.find("view-display-id-hub_event_future"):]
    res, vus = [], set()
    for it in re.split(r'<div class="view-mode-3-cols node--type-event">', v)[1:]:
        cat = re.search(r'field--name-field-uppertitle field__item">(.*?)</span>', it)
        cat = texte(cat.group(1)) if cat else ""
        dates = re.search(r'field--name-field-dates-text">(.*?)</span>', it, re.S)
        h3 = re.search(r"<h3>(.*?)</h3>", it, re.S)
        url = re.search(r'href="(https://www.guimet.fr/fr/[^"]+)" class="read-more-link"', it)
        if not (dates and h3 and url):
            continue
        titre, dtxt, url = texte(h3.group(1)), texte(dates.group(1)).replace("\xa0", " "), url.group(1)
        if not GARDE.search(cat) or re.search(r"atelier|visite|spectacle|famille", cat + " " + titre, re.I):
            continue
        if dtxt.lower().startswith("du "):  # festival sur plusieurs jours
            continue
        seances = []
        for m in DATE.finditer(dtxt):
            jour = dt.date(int(m.group(3)), MOIS.index(m.group(2).lower()) + 1, int(m.group(1)))
            fin_h = f"{int(m.group(6)):02d}:{m.group(7) or '00'}" if m.group(6) else None
            # « … à 17h : Keigo Higashino, entre mémoire et transmission » → sous-titre de la séance
            apres = re.match(r"\s*:\s*(.*?)(?=(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche) \d|$)",
                             dtxt[m.end():], re.I)
            seances.append((jour, f"{int(m.group(4)):02d}:{m.group(5) or '00'}", fin_h,
                            apres.group(1).strip() if apres and apres.group(1).strip() else None))
        seances = [s for s in seances if debut <= s[0] <= fin]
        if not seances:
            continue
        img = re.search(r'<img[^>]+src="([^"]+)"', it)
        img = BASE + html.unescape(img.group(1)) if img else None
        teaser = re.search(r'field--name-field-teaser[^>]*>(.*?)</div>', it, re.S)
        prix = acces = None
        lieu, adresse = "Musée Guimet, auditorium", "6 place d'Iéna"
        try:
            p = get(url)
            x = texte(p[p.find("<main"):])
            info = re.search(r"Informations pratiques(.{0,250})", x)
            if info:
                prix = prix_txt(txt=info.group(1))
                if "Maison Guimet" in info.group(1):  # hôtel d'Heidelbach
                    lieu, adresse = "Maison Guimet (hôtel d'Heidelbach)", "19 avenue d'Iéna"
                if re.search(r"complet", info.group(1), re.I):
                    acces = "Complet"
                elif re.search(r"r[ée]servation (obligatoire|conseill)", info.group(1), re.I):
                    acces = "Sur inscription"
            grand = og_image(p)
            if grand and "logo" not in grand.lower():
                img = grand
        except Exception:
            pass
        time.sleep(0.5)
        for jour, debut_h, fin_h, sous in seances:
            if (jour, url, sous) in vus:
                continue
            vus.add((jour, url, sous))
            res.append(fiche(ville="paris", title=f"{titre} : {sous}" if sous else titre, day=jour.isoformat(),
                             start=debut_h, end=fin_h, lieu=lieu, adresse=adresse, arrondissement="16e", prix=prix, acces=acces, url=url,
                             img=img, credit=SOURCE, source=SOURCE,
                             resume=" · ".join(x for x in (cat, texte(teaser.group(1)) if teaser else "") if x) or None))
    return res


if __name__ == "__main__":
    lancer(globals())
