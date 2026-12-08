"""Villa Gillet : page publique /calendrier/ (HTML WordPress, cartes avec date « 21 Nov 2026, 19h00 », type, titre, visuel).
Pour chaque événement dans la fenêtre : la page de l'événement donne le lieu (#lieu), le prix et le texte.
Le 08/12/2026, le dernier événement publié date du 27/11 (saison en cours de programmation) : 0 fiche est normal."""
import re
import sys
import time
import datetime as dt

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _commun import get, texte, fiche, prix_txt, lancer

SOURCE = "Villa Gillet"
VILLES = ["lyon"]
BASE = "https://www.villagillet.net"
MOIS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
MOIS.update({"fév": 2, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "aoû": 8, "déc": 12, "janv": 1, "févr": 2})
PAS = re.compile(r"atelier|webradio|résidence|mentorat", re.I)


def collect(debut, fin):
    h = get(BASE + "/calendrier/")
    res, vus = [], set()
    for a in re.findall(r'<article class="post-\d+ evenement(.*?)</article>', h, re.S):
        url = re.search(r'href="(https://www.villagillet.net/evenement/[^"]+)"', a)
        d = re.search(r'dce-meta-date[^"]*">\s*(\d{1,2}) (\w+)\.? (\d{4}), (\d{1,2})h(\d{2})', a)
        if not url or not d or url.group(1) in vus:
            continue
        vus.add(url.group(1))
        mois = MOIS.get(d.group(2).lower()[:4]) or MOIS.get(d.group(2).lower()[:3])
        if not mois:
            continue
        jour = dt.date(int(d.group(3)), mois, int(d.group(1)))
        typ = texte((re.search(r'dce-taxonomy-type_evenement">(.*?)</ul>', a, re.S) or [0, ""])[1])
        titre = texte((re.search(r'dce-post-title">(.*?)</h2>', a, re.S) or [0, ""])[1])
        if not (debut <= jour <= fin) or not titre or PAS.search(typ + " " + titre):
            continue
        p = get(url.group(1))
        time.sleep(1)
        lieu = texte((re.search(r'id="lieu".*?<a [^>]*>(.*?)</a>', p, re.S) or [0, ""])[1]) or None
        img = re.search(r'background-image: url\("?(https://www.villagillet.net/wp-content/uploads/[^")]+)', p) or \
            re.search(r"background-image: url\((https://[^)]+)\)", a)
        corps = texte((re.search(r'data-elementor-type="single-post"[^>]*>(.*?)Saison 20', p, re.S) or [0, ""])[1])
        res.append(fiche(ville="lyon", title=titre, day=jour.isoformat(), start=f"{int(d.group(4)):02d}:{d.group(5)}",
                         lieu=lieu, prix=prix_txt(txt=corps[:600]), url=url.group(1), img=img.group(1) if img else None,
                         credit=SOURCE, source=SOURCE, resume=corps[:300] or None,
                         acces="Sur inscription" if "Réserver" in corps[:600] else None))
    return res


if __name__ == "__main__":
    lancer(globals())
