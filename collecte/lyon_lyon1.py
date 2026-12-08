"""Université Claude Bernard Lyon 1 : page publique /agenda (HTML, cartes date + type + titre), surtout les conférences
de l'Université Ouverte. La page de l'événement donne le lieu (avec code postal) et la « Liste des horaires ».
Pas d'image sur ces pages (og:image absente, logo seulement sur uo.univ-lyon1.fr)."""
import re
import sys
import time
import datetime as dt

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _commun import get, texte, fiche, lancer

SOURCE = "Université Lyon 1 (Université Ouverte)"
VILLES = ["lyon"]
BASE = "https://www.univ-lyon1.fr"
MOIS = {m: i + 1 for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
PAS = re.compile(r"spectacle|concert|th[ée][âa]tre|danse|congr[èe]s|colloque|soutenance|atelier|forum|salon|restitution", re.I)


def _arr(cp):
    return ("1er" if cp == "69001" else cp[-1] + "e") if re.fullmatch(r"6900\d", cp or "") else None


def collect(debut, fin):
    h = get(BASE + "/agenda")
    res, vus = [], set()
    for url, bloc in re.findall(r'<a href="(https://www.univ-lyon1.fr/agenda/[^"]+)" class="event-card">(.*?)</a>', h, re.S):
        titre = texte((re.search(r'event-card__title">(.*?)</h3>', bloc, re.S) or [0, ""])[1])
        if url in vus or not titre or PAS.search(titre):
            continue
        vus.add(url)
        p = get(url)
        time.sleep(1)
        main = (re.search(r"<main.*?</main>", p, re.S) or [p])[0]
        info = (re.search(r'<div class="rich-content" >(.*?)</div>', main, re.S) or [0, ""])[1]
        lignes = [texte(x) for x in re.split(r"<br\s*/?>", info) if texte(x)]
        cp = re.search(r"\b(69\d{3})\b", texte(info))
        if cp is None and re.search(r"\b(0[0-9]|[1-9]\d)\d{3}\b", texte(info)):
            continue
        idx = next((i for i, l in enumerate(lignes) if re.search(r"\b69\d{3}\b", l)), None)
        adresse = re.sub(r"\s*[—-]?\s*69\d{3}.*$", "", lignes[idx]).strip() if idx is not None else None
        if idx and not adresse:  # code postal seul sur sa ligne : la rue est la ligne d'avant
            idx -= 1
            adresse = lignes[idx]
        lieu = ", ".join(lignes[:min(idx, 2)]) if idx else (lignes[0] if lignes else None)
        acces = "Sur inscription" if re.search(r"sur (r[ée]servation|inscription)", texte(info), re.I) else (
            "Entrée libre" if re.search(r"sans r[ée]servation|entr[ée]e libre", texte(info), re.I) else None)
        for hor in re.findall(r"<h3[^>]*>\s*(Le [^<]+)</h3>", main):
            d = re.search(r"(\d{1,2})(?:er)? (%s) (\d{4})" % "|".join(MOIS), hor)
            if not d:
                continue
            jour = dt.date(int(d.group(3)), MOIS[d.group(2)], int(d.group(1)))
            if not (debut <= jour <= fin):
                continue
            hs = re.findall(r"(\d{1,2})h(\d{2})?", hor)
            f = lambda x: f"{int(x[0]):02d}:{x[1] or '00'}"
            res.append(fiche(ville="lyon", title=titre, day=jour.isoformat(), start=f(hs[0]) if hs else None,
                             end=f(hs[1]) if len(hs) > 1 else None, lieu=lieu, adresse=adresse,
                             arrondissement=_arr(cp.group(1)) if cp else None, prix="Gratuit" if re.search(r"gratuit", texte(info), re.I) else None,
                             acces=acces, url=url, img=None, credit=None, source=SOURCE))
    return res


if __name__ == "__main__":
    lancer(globals())
