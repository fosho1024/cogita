"""Le Gyptis (cinéma de la Friche, Marseille 3e) : séances avec rencontre, débat ou intervenant.

Méthode : page HTML « Séances et événements » (tout le programme en cours, une carte par séance avec `data-date`,
heure, catégories et note « En présence de… »). L'API WordPress demande une connexion (401), elle n'est pas utilisée.
Une seule requête. robots.txt : seul /wp/wp-admin/ est interdit.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from _commun import fiche, get, lancer, texte  # noqa: E402

SOURCE = "Le Gyptis"
VILLES = ["marseille"]
PAGE = "https://cinemalegyptis.org/seances-et-evenements/"
CATS = re.compile(r"rencontre|cin[ée]-philo|conf[ée]rence|table ronde|s[ée]ance sp[ée]ciale", re.I)
PARLE = re.compile(r"pr[ée]sence|d[ée]bat|rencontre|participation d|[ée]change|discussion|conf[ée]rence|"
                   r"table ronde|ciné-philo|intervention", re.I)


def collect(debut, fin):
    h = get(PAGE)
    adr = re.search(r"(\d+,? rue Loubon)\s*-?\s*(130\d\d)", h)
    adresse = adr.group(1) if adr else None
    fiches = []
    for c in re.split(r'<div class="event thumb', h)[1:]:
        d = re.search(r'data-date="(\d{4}-\d\d-\d\d)"', c)
        if not d or not debut.isoformat() <= d.group(1) <= fin.isoformat():
            continue
        cats = [texte(x) for x in re.findall(r'class="tag"[^>]*>(.*?)</a>', c, re.S)]
        note = " ".join(texte(x) for x in re.findall(r'class="screening-note">(.*?)</div>', c, re.S))
        if "Jeune public" in cats or not (any(CATS.search(x) for x in cats) or PARLE.search(note)):
            continue
        if not PARLE.search(note + " " + " ".join(cats)) or re.search(r"\batelier\b", note[:20], re.I):
            continue
        t = re.search(r'<h3 class="title[^"]*">\s*<a href="([^"]+)">(.*?)</a>', c, re.S)
        if not t:
            continue
        heure = re.search(r'<div class="title is-5">\s*(\d{1,2})h(\d{2})?\s*</div>', c)
        img = re.search(r'<img[^>]+src="([^"]+)"', c)
        film = texte(t.group(2))
        pres = re.search(r"en pr[ée]sence (d[^.·]{5,120})", note, re.I)
        if pres:
            titre = f"« {film} », en présence {pres.group(1).strip()}"
        elif re.search(r"cin[ée]-d[ée]bat", note, re.I):
            titre = f"Ciné-débat « {film} »"
        elif "Rencontre" in cats:
            titre = f"Rencontre autour de « {film} »"
        else:
            titre = f"« {film} »"
        fiches.append(fiche(ville="marseille", title=titre, day=d.group(1),
                            start=f"{int(heure.group(1)):02d}:{heure.group(2) or '00'}" if heure else None,
                            lieu="Le Gyptis", adresse=adresse, arrondissement="3e" if adr and adr.group(2) == "13003" else None,
                            prix=None, acces=None, url=t.group(1), img=img.group(1) if img else None,
                            credit=SOURCE, source=SOURCE, resume=note or None))
    return fiches


if __name__ == "__main__":
    lancer(globals())
