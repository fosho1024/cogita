"""mk2 (rencontres, mk2 Institut, cinéma clubs, avant-premières en présence) : données JSON embarquées dans la page
publique /evenements (charge utile Next.js), adresses des salles lues dans la page /salles.

Limite : la page liste chaque événement avec sa prochaine séance seulement (les pages d'événement chargent leurs
séances en JavaScript). Un cycle de conférences donne donc une fiche par nuit, sa prochaine date.
Gardés : conférences ; cinéma clubs, avant-premières, premières et séances exclusives si « Équipe du film »,
« Avec invité » ou si la description annonce une présentation, un débat, une rencontre.
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, en_paris, arr_paris, fiche, lancer  # noqa: E402

SOURCE = "mk2"
VILLES = ["paris"]
BASE = "https://www.mk2.com"
PARLE = re.compile(r"présentée? par|en présence|débat|rencontre|discussion|échange|conférence|animée? par|"
                   r"masterclass|dialogue|suivie? d'un", re.I)


def _charge(page):
    """Concatène les morceaux self.__next_f.push([1,"…"]) de la page (chaînes JSON)."""
    out = []
    for x in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', page, re.S):
        try:
            out.append(json.loads('"' + x + '"'))
        except ValueError:
            pass
    return "".join(out)


def _objets(texte_brut, motif):
    dec = json.JSONDecoder()
    for m in re.finditer(motif, texte_brut):
        try:
            yield dec.raw_decode(texte_brut, m.start())[0]
        except ValueError:
            continue


def _salles():
    """id Vista (« 0003 ») → (nom, adresse, code postal), depuis les objets salle de la page /salles."""
    big = _charge(get(BASE + "/salles"))
    res = {}
    petits = {"de", "la", "du", "des", "le", "st"}
    for m in re.finditer(r'\{"id":"(\d{4})","city":', big):
        try:
            o = json.JSONDecoder().raw_decode(big, m.start())[0]
        except ValueError:
            continue
        cp = re.search(r'"zipcode":"(\d{5})"', big[m.start():m.start() + 8000])
        rue = " ".join(w if w in petits else w.capitalize() for w in (o.get("address2") or "").lower().split())
        res.setdefault(o["id"], ("mk2 " + o.get("name", ""), rue or None, cp.group(1) if cp else None))
    return res


def _prix(tarifs):
    v = sorted({t["price"] for t in tarifs or [] if isinstance(t.get("price"), (int, float)) and t["price"] > 0
                and not re.search(r"carte|illimit|porteur|abonn|pass", t.get("title", ""), re.I)})
    if not v:
        return None
    f = lambda n: (str(int(n)) if n == int(n) else str(n).replace(".", ","))
    return f"{f(v[0])} €" if len(v) == 1 else f"{f(v[0])} à {f(v[-1])} €"


def collect(debut, fin):
    salles = _salles()
    time.sleep(0.5)
    big = _charge(get(BASE + "/evenements"))
    res, vus = [], set()
    for o in _objets(big, r'\{"id":"\d+","slug":"'):
        if o["id"] in vus or not o.get("nextSession"):
            continue
        vus.add(o["id"])
        typ = (o.get("type") or {}).get("name", "")
        genres = {g.get("name") for g in o.get("genres") or []}
        desc = o.get("description") or ""
        if typ == "Conférences":
            pass
        elif typ in ("Cinéma club", "Avant-première", "Première", "Séance exclusive"):
            if not (genres & {"Équipe du film", "Avec invité"} or PARLE.search(desc)):
                continue
        else:
            continue
        ns = o["nextSession"]
        d = en_paris(ns["showTime"])
        if not (debut <= d.date() <= fin):
            continue
        nom, adresse, cp = salles.get(ns.get("cinemaId"), ("mk2", None, None))
        res.append(fiche(ville="paris", title=o["name"], day=d.date().isoformat(), start=d.strftime("%H:%M"),
                         lieu=nom, adresse=adresse, arrondissement=arr_paris(cp),
                         prix=_prix(o.get("tarifs")), acces="Complet" if ns.get("isSoldOut") else None,
                         url=f"{BASE}/evenement/{o['slug']}", img=o.get("graphicLandscapeUrl") or o.get("graphicPortraitUrl"),
                         credit=SOURCE, theme=None if typ == "Conférences" else "cinema", source=SOURCE, resume=desc))
    return res


if __name__ == "__main__":
    lancer(globals())
