"""Videodrome 2 (cinéma associatif, 49 cours Julien, Marseille 6e) : séances avec discussion, débat ou invité.

Méthode : API WordPress publique (`/wp-json/wp/v2/posts`) : une publication par séance ; la date de séance est la
première ligne du contenu (« Jeudi 10 décembre 2026 · 18h00 »), un lieu extérieur est donné par « Localisation : ».
On garde les séances dont le texte annonce une discussion, un échange, un débat, une présence ou un plateau radio
(avant la liste « Les séances passées »). Jeune public, ateliers et soirées festives écartés.
robots.txt : seuls /wp-admin/ et un dossier technique sont interdits.
"""
import datetime as dt
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _commun import fiche, get_json, lancer  # noqa: E402

SOURCE = "Videodrome 2"
VILLES = ["marseille"]
API = "https://www.videodrome2.fr/wp-json/wp/v2/posts"
MOIS = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"])}
PARLE = re.compile(r"en pr[ée]sence|suivi[es]* d.{0,15}(discussion|[ée]change|d[ée]bat|rencontre|conversation)|"
                   r"discussion avec|[ée]change avec|d[ée]bat avec|rencontre avec|plateau radio|conf[ée]rence|"
                   r"table ronde|en dialogue|[ée]mission de radio enregistr[ée]e", re.I)
EXCLURE = re.compile(r"jeune public|atelier|soir[ée]e d.ouverture|porn|performance sonore|concert|\bdj\b", re.I)


def arr_marseille(cp):
    m = re.match(r"130(\d\d)$", str(cp or "").strip())
    if not m or not 1 <= int(m.group(1)) <= 16:
        return None
    n = int(m.group(1))
    return "1er" if n == 1 else f"{n}e"


def _lignes(rendu):
    t = html.unescape(re.sub(r"<[^>]+>", "\n", rendu))
    return [re.sub(r"\s+", " ", l).strip() for l in t.splitlines() if l.strip()]


def collect(debut, fin):
    depuis = (debut - dt.timedelta(days=120)).isoformat() + "T00:00:00"
    fiches, page = [], 1
    while page <= 5:
        posts = get_json(API, {"per_page": 50, "page": page, "after": depuis,
                               "_fields": "link,title,content,jetpack_featured_media_url"})
        for p in posts:
            titre = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", p["title"]["rendered"]))).strip()
            if EXCLURE.search(titre):
                continue
            L = _lignes(p["content"]["rendered"])
            fin_bloc = next((i for i, l in enumerate(L) if re.match(
                r"(Les séances passées|Toutes les séances|Informations pratiques|Prendre son adhésion|Rejoindre l)", l)), len(L))
            tout = " ".join(L)
            # la liste « Toutes les séances » répète chaque séance avec son propre résumé (invités, lieu)
            bloc = []
            for i in range(fin_bloc, len(L)):
                if L[i] == titre:
                    for l2, l3 in zip(L[i + 1:], L[i + 2:] + [""]):
                        if re.match(r"(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche) \d", l3, re.I) and bloc:
                            break
                        bloc.append(l2)
                    break
            L = L[:fin_bloc]
            if not L:
                continue
            m = re.match(r"(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\s+(\d{1,2})(?:er)?\s+(\w+)\s+(\d{4})"
                         r"\s*·\s*(\d{1,2})h(\d{2})?(?:\s*[–-]\s*(\d{1,2})h(\d{2})?)?", L[0], re.I)
            if not m or m.group(2).lower() not in MOIS:
                continue
            jour = dt.date(int(m.group(3)), MOIS[m.group(2).lower()], int(m.group(1)))
            if not debut <= jour <= fin:
                continue
            txt = " ".join(L + ["Tout le programme"] + bloc)
            # on cherche l'annonce d'un échange hors de l'édito générique du festival
            corps = txt.split("Tout le programme", 1)[-1] if "Tout le programme" in txt else txt
            intro = txt.split("Édito", 1)[0]
            if not (PARLE.search(txt) or PARLE.search(titre)):
                continue
            lieu, adresse, cp = "Videodrome 2", "49 cours Julien", "13006"
            loc = re.search(r"Localisation : (.+?), (\d[\d-]*,? [^,]+), (130\d\d) Marseille", txt)
            if loc:
                lieu, adresse, cp = loc.group(1), loc.group(2), loc.group(3)
            mm = PARLE.search(txt, len(L[0]))
            phrase = None
            if mm:
                a = max(txt.rfind(". ", 0, mm.start()) + 2, txt.rfind("Tout le programme", 0, mm.start()) + 18,
                        mm.start() - 160, 0)
                phrase = txt[a:mm.end() + 200].strip()
            prix = "Prix libre (adhésion dès 8 €)" if re.search(r"prix libre", tout, re.I) and re.search(r"adh[ée]sion", tout, re.I) else None
            fiches.append(fiche(ville="marseille", title=titre, day=jour.isoformat(),
                                start=f"{int(m.group(4)):02d}:{m.group(5) or '00'}",
                                end=f"{int(m.group(6)) % 24:02d}:{m.group(7) or '00'}" if m.group(6) else None,
                                lieu=lieu, adresse=adresse, arrondissement=arr_marseille(cp), prix=prix, acces=None,
                                url=p["link"], img=p.get("jetpack_featured_media_url") or None, credit=SOURCE,
                                source=SOURCE, resume=phrase))
        if len(posts) < 50:
            break
        page += 1
        time.sleep(1)
    return fiches


if __name__ == "__main__":
    lancer(globals())
