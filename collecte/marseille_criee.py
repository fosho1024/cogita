"""La Criée, Théâtre national de Marseille (30 quai de Rive Neuve, 7e) : échanges avec les équipes, rencontres, lectures.

Méthode : page /agenda (application Inertia) : tout l'agenda des ~30 prochains jours est dans l'attribut JSON
`data-page` (occurrences par jour, type, heure, lieu, gratuité, visuel et crédit). Une seule requête, plus une
page suivante (`?from=`) si `has_more` et la fenêtre n'est pas couverte. Spectacles et visites écartés.
robots.txt : seul /admin est interdit.
"""
import html
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _commun import fiche, get, lancer  # noqa: E402

SOURCE = "La Criée, Théâtre national de Marseille"
VILLES = ["marseille"]
PAGE = "https://theatre-lacriee.com/agenda"
GARDER = re.compile(r"[ée]change|rencontre|conf[ée]rence|lecture|table ronde|d[ée]bat|bord de plateau|discussion|"
                    r"conversation|causerie|apr[èe]s-spectacle", re.I)


def collect(debut, fin):
    fiches, depuis = [], None
    for _ in range(3):
        h = get(PAGE, {"from": depuis} if depuis else None)
        props = json.loads(html.unescape(re.search(r'data-page="([^"]+)"', h).group(1)))["props"]
        for jour, v in (props.get("dates") or {}).items():
            if not debut.isoformat() <= jour <= fin.isoformat():
                continue
            for o in v.get("occurrences", []):
                d = o.get("datable") or {}
                if o.get("type", "").startswith(("Spectacle", "Visite")) or not GARDER.search(
                        (o.get("type") or "") + " " + (d.get("title") or "")):
                    continue
                if o.get("status") and re.search(r"annul", str(o["status"]), re.I):
                    continue
                m = re.match(r"(\d{1,2})h(\d{2})?", o.get("time") or "")
                lieu = (o.get("venue") or {}).get("title") if isinstance(o.get("venue"), dict) else None
                hors = bool(o.get("offsite"))
                info = (o.get("checkout") or {}).get("info") or ""
                cover = d.get("cover") or {}
                fiches.append(fiche(ville="marseille", title=re.sub(r"\s+", " ", d.get("title") or ""), day=jour,
                                    start=f"{int(m.group(1)):02d}:{m.group(2) or '00'}" if m else None,
                                    lieu=lieu or ("La Criée, Théâtre national de Marseille" if not hors else None),
                                    adresse=None if hors else "30 quai de Rive Neuve",
                                    arrondissement=None if hors else "7e",
                                    prix="Gratuit" if o.get("free") else None,
                                    acces="Sur inscription" if re.search(r"r[ée]servation|inscription", info, re.I) else None,
                                    url=d.get("url"), img=cover.get("url"),
                                    credit=(cover.get("caption") or "").replace("©", "").strip() or SOURCE,
                                    source=SOURCE, resume=o.get("type")))
        if not props.get("has_more") or not props.get("to") or props["to"] >= fin.isoformat():
            break
        depuis = props["to"]
        time.sleep(1.5)
    return fiches


if __name__ == "__main__":
    lancer(globals())
