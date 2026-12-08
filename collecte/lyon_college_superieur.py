"""Le Collège Supérieur (Lyon 7e) : billetterie Mapado publique, page d'accueil collegesuperieur.mapado.com.
Les données sont dans le JSON `__NEXT_DATA__` de la page (titre, date, salle avec adresse et code postal, visuel).
On ne touche pas à `/api/` (interdit par robots.txt) : une seule page lue."""
import json
import re
import sys
import datetime as dt

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _commun import get, fiche, lancer

SOURCE = "Le Collège Supérieur"
VILLES = ["lyon"]
BASE = "https://collegesuperieur.mapado.com"
MOIS = {"janv": 1, "févr": 2, "mars": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "août": 8, "sept": 9, "oct": 10, "nov": 11, "déc": 12}


def collect(debut, fin):
    h = get(BASE + "/")
    d = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S).group(1))
    res = []
    for m in d["props"]["pageProps"]["entities"]["ticketings"]["hydra:member"]:
        if m.get("type") != "dated_events":
            continue
        sd = m.get("sellingDeviceSchedule") or {}
        quand = next(iter(sd.values()), {}).get("fr", "")
        x = re.match(r"\w+\.? (\d{1,2}) ([a-zéû]+)\.? (\d{4}) à (\d\d:\d\d)$", quand)
        if not x or x.group(2) not in MOIS:
            continue  # plusieurs dates ou format inconnu : on ne devine pas
        jour = dt.date(int(x.group(3)), MOIS[x.group(2)], int(x.group(1)))
        if not (debut <= jour <= fin):
            continue
        v = m.get("venue") or {}
        cp = v.get("zipCode") or ""
        arr = ("1er" if cp == "69001" else cp[-1] + "e") if re.fullmatch(r"6900\d", cp) else None
        media = (m.get("mediaList") or [{}])[0].get("path")
        res.append(fiche(ville="lyon", title=m["title"], day=jour.isoformat(), start=x.group(4), lieu=v.get("name"),
                         adresse=(v.get("address") or "").strip() or None, arrondissement=arr,
                         acces="Complet" if m.get("availabilityStatus") == "soldOut" else None,
                         url=f"{BASE}/event/{m['slug']}", img=f"https://img.mapado.net/{media}" if media else None,
                         credit=SOURCE, source=SOURCE, theme="philo" if re.search(r"philo", m["title"], re.I) else None))
    return res


if __name__ == "__main__":
    lancer(globals())
