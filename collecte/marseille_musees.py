"""Musées de Marseille (musees.marseille.fr, Ville de Marseille) : conférences, tables rondes, projections-débats.

Méthode : page HTML « L'agenda des musées » (une carte par événement : thème, titre, musée, dates en texte libre,
visuel), filtrée sur les thèmes qui font parler quelqu'un ; puis une requête par événement gardé pour l'adresse,
le tarif et le résumé. Les dates n'ont pas d'année : année en cours, ou suivante si le mois est déjà passé.
Les visites, ateliers, contes et animations sont écartés. robots.txt : rien d'interdit sur ces pages.
"""
import datetime as dt
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _commun import fiche, get, lancer, og_image, prix_txt, texte  # noqa: E402

SOURCE = "Musées de Marseille"
VILLES = ["marseille"]
BASE = "https://musees.marseille.fr"
THEMES = re.compile(r"conf[ée]rence|table|rencontre|d[ée]bat|lecture|projection|cin[ée]ma|colloque|s[ée]minaire", re.I)
PARLE = re.compile(r"conf[ée]rence|rencontre|d[ée]bat|table ronde|dialogue|conversation|masterclass|en pr[ée]sence|"
                   r"festival risc|lecture", re.I)
MOIS = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"])}


def arr_marseille(cp):
    m = re.match(r"130(\d\d)$", str(cp or "").strip())
    if not m or not 1 <= int(m.group(1)) <= 16:
        return None
    n = int(m.group(1))
    return "1er" if n == 1 else f"{n}e"


def dates(txt, auj):
    """« Mercredis 2, 9 et 16 décembre à 15h30 » → ([dates], "15:30", None). Plages « Du … au … » ignorées."""
    if re.match(r"\s*du\s", txt, re.I) or re.search(r"tous les|chaque|les (mercredis|samedis)", txt, re.I):
        return [], None, None
    jours = []
    for m in re.finditer(r"((?:\d{1,2}(?:er)?)(?:\s*,\s*\d{1,2}|\s+et\s+\d{1,2})*)\s+(" + "|".join(MOIS) + r")", txt, re.I):
        mois = MOIS[m.group(2).lower()]
        an = auj.year if mois >= auj.month else auj.year + 1
        for n in re.findall(r"\d{1,2}", m.group(1)):
            try:
                jours.append(dt.date(an, mois, int(n)))
            except ValueError:
                pass
    h = re.search(r"(?:à|de)\s+(\d{1,2})h(\d{2})?(?:\s+à\s+(\d{1,2})h(\d{2})?)?", txt)
    debut = f"{int(h.group(1)):02d}:{h.group(2) or '00'}" if h else None
    fin = f"{int(h.group(3)):02d}:{h.group(4) or '00'}" if h and h.group(3) else None
    return jours, debut, fin


def collect(debut, fin):
    h = get(BASE + "/lagenda-des-musees")
    time.sleep(1.5)
    fiches = []
    for c in re.split(r'<div class="bk-card', h)[1:]:
        th = re.search(r'<div class="theme">\s*(.*?)\s*</div>', c, re.S)
        t = re.search(r'<h3 class="title">(.*?)</h3>', c, re.S)
        d = re.search(r'<div class="dates_plain_txt">\s*(.*?)\s*</div>', c, re.S)
        u = re.search(r'<a href="(/[^"]+)"', c)
        if not (th and t and d and u):
            continue
        theme, titre, quand = texte(th.group(1)), texte(t.group(1)), texte(d.group(1))
        if not THEMES.search(theme) or re.search(r"annul[ée]", titre + " " + quand, re.I):
            continue
        if theme.lower().startswith("projection") and not PARLE.search(titre):
            continue
        jours, h1, h2 = dates(quand, debut)
        jours = [j for j in jours if debut <= j <= fin]
        if not jours:
            continue
        url = BASE + u.group(1)
        try:
            p = get(url)
        except RuntimeError as e:
            print("  saut :", e)
            continue
        time.sleep(1.5)
        txt = texte(p[p.find("<main"):] if "<main" in p else p)
        lieu = re.search(r"Lieu (.*?) Adresse", txt)
        adr = re.search(r"Adresse (.*?) (130\d\d) Marseille", txt)
        tarif = re.search(r"Tarifs? (.{3,80}?) (?:Agenda|Public|Réservation|Informations)", txt)
        resume = re.search(re.escape(titre) + r" (.{40,400})", txt[txt.find("Tarif"):] if "Tarif" in txt else txt)
        img = re.search(r'<img class="of-img" src="([^"]+)"', c)
        img = (og_image(p) or (BASE + html.unescape(img.group(1)) if img else None) or "").replace("http://", "https://") or None
        for j in jours:
            fiches.append(fiche(ville="marseille", title=re.sub(r"\s+-\s+[A-Z\[\]a-zé]+$", "", titre), day=j.isoformat(),
                                start=h1, end=h2, lieu=lieu.group(1) if lieu else texte(
                                    (re.search(r'museum-name">(.*?)</div>', c, re.S) or [None, ""])[1]),
                                adresse=adr.group(1).strip(" ,") if adr else None,
                                arrondissement=arr_marseille(adr.group(2)) if adr else None,
                                prix=prix_txt(txt=tarif.group(1)) if tarif else None,
                                acces="Complet" if "COMPLET" in titre else (
                                    "Sur inscription" if re.search(r"sur (inscription|r[ée]servation)|r[ée]servation obligatoire", txt, re.I) else None),
                                url=url, img=img, credit=SOURCE,
                                source=SOURCE, resume=resume.group(1) if resume else None))
    return fiches


if __name__ == "__main__":
    lancer(globals())
