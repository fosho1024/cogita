"""Festival RISC (Rencontres Internationales Sciences & Cinéma), Marseille, chaque mois de décembre.

Méthode : API WordPress publique (`/wp-json/wp/v2/pages`) : une page par séance, au slug daté
(« mardi-8-decembre-2026-19h »). Le contenu donne lieu, films, invités, adresse et tarif. Séances scolaires écartées.
Une seule requête (100 pages modifiées depuis 6 mois). robots.txt : seul /wp-admin/ est interdit.
"""
import datetime as dt
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from _commun import fiche, get_json, lancer, prix_txt  # noqa: E402

SOURCE = "Festival RISC (Rencontres Internationales Sciences & Cinéma)"
VILLES = ["marseille"]
API = "https://festivalrisc.org/wp-json/wp/v2/pages"
MOIS = {m: i + 1 for i, m in enumerate(["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout",
                                         "septembre", "octobre", "novembre", "decembre"])}
SLUG = re.compile(r"/(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)-(\d{1,2})-([a-z]+)-(\d{4})-(\d{1,2})h(\d{2})?")


def arr_marseille(cp):
    m = re.match(r"130(\d\d)$", str(cp or "").strip())
    if not m or not 1 <= int(m.group(1)) <= 16:
        return None
    n = int(m.group(1))
    return "1er" if n == 1 else f"{n}e"


def _lignes(rendu):
    t = html.unescape(re.sub(r"<[^>]+>", "\n", re.sub(r"<style.*?</style>", "", rendu, flags=re.S)))
    return [re.sub(r"\s+", " ", l).strip() for l in t.splitlines() if l.strip()]


def _majuscule(l):
    lettres = [c for c in l if c.isalpha()]
    return len(lettres) >= 3 and sum(c.isupper() for c in lettres) / len(lettres) > 0.8


def _phrase(t):
    """« LES LUMIÈRES D’UNE VILLE » → « Les lumières d’une ville » (titres publiés en capitales)."""
    t = t.strip().lower()
    return t[:1].upper() + t[1:]


def collect(debut, fin):
    depuis = (dt.date.today() - dt.timedelta(days=180)).isoformat() + "T00:00:00"
    pages = get_json(API, {"per_page": 100, "modified_after": depuis, "_fields": "link,title,content"})
    fiches = []
    for p in pages:
        m = SLUG.search(p["link"])
        if not m or m.group(2) not in MOIS:
            continue
        jour = dt.date(int(m.group(3)), MOIS[m.group(2)], int(m.group(1)))
        if not debut <= jour <= fin:
            continue
        rendu = p["content"]["rendered"]
        L = _lignes(rendu)
        txt = " ".join(L)
        if re.search(r"niveaux? de classes|s[ée]ance scolaire", txt, re.I):
            continue
        # « 19h - Cinéma Artplexe - Séance d'ouverture » ou « 14h30 - Alcazar | « THÈME » | Durée … »
        tete = next((l for l in L if re.match(r"\d{1,2}h\d{0,2}\s*-", l)), "")
        parts = [x.strip() for x in re.split(r"\s+-\s+|\s*\|\s*", tete) if x.strip()]
        venue = parts[1] if len(parts) > 1 else None
        label = " · ".join(x for x in parts[2:] if not re.match(r"dur[ée]e|à partir de", x, re.I)).strip(" «»")
        films = [L[i] for i in range(len(L) - 1) if _majuscule(L[i]) and re.match(r"(de\s|d[’'])", L[i + 1])]
        titre = "RISC · " + (label[:1].upper() + label[1:] if label else "Séance")
        if films:
            titre += " : " + ", ".join(f"« {_phrase(f)} »" for f in films[:3]) + (" …" if len(films) > 3 else "")
        pres = re.search(r"(En pr[ée]sence d.{5,600}?)(?= Infos pratiques|$)", txt)
        if not pres and not re.search(r"[ée]change|d[ée]bat|rencontre", txt, re.I):
            continue  # pas d'intervenant annoncé
        # Infos pratiques : lieu, adresse « 125 La Canebière 13001 Marseille »
        adresse = cp = None
        if "Infos pratiques" in L:
            bloc = L[L.index("Infos pratiques") + 1:]
            for i, l in enumerate(bloc[:4]):
                mm = re.search(r"(.*?),?\s*(13\d{3})\s+Marseille", l)
                if mm:
                    cp = mm.group(2)
                    adresse = mm.group(1).strip(" ,") or (bloc[i - 1] if i else None)
                    if i >= 1 and not venue:
                        venue = bloc[0]
                    break
        tarif = re.search(r"Tarif\s*:\s*([^|]{1,80}?)(?= R[ée]server| Pas de r| \:|$)", txt)
        prix = prix_txt(txt=tarif.group(1)) if tarif else None
        if tarif and re.search(r"prix libre", tarif.group(1), re.I):
            prix = re.sub(r"[()]", "", tarif.group(1)).strip()
        acces = "Sur inscription" if re.search(r"r[ée]servation (obligatoire|auprès)|sur inscription", txt, re.I) \
            else ("Entrée libre" if re.search(r"pas de r[ée]servation", txt, re.I) else None)
        if re.search(r"\bCOMPLET\b", txt):
            acces = "Complet"
        img = re.search(r'<img[^>]+src="([^"]+)"', rendu)
        fiches.append(fiche(ville="marseille", title=titre, day=jour.isoformat(),
                            start=f"{int(m.group(4)):02d}:{m.group(5) or '00'}", end=None, lieu=venue,
                            adresse=adresse, arrondissement=arr_marseille(cp), prix=prix, acces=acces,
                            url=p["link"], img=img.group(1) if img else None, credit="Festival RISC",
                            source=SOURCE, resume=pres.group(1) if pres else None))
    return fiches


if __name__ == "__main__":
    lancer(globals())
