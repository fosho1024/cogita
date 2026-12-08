"""Médiathèques de Villeurbanne (Maison du livre, de l'image et du son, Le Tonkin, Le Rize…) : API JSON publique
du plugin EventON de leur agenda WordPress, https://mediatheques.villeurbanne.fr/agenda/wp-json/eventon/events
(une seule requête, ~1 Mo, tous les événements avec heure en epoch UTC, lieu, adresse, visuel, sous-titre).

Le même agenda est aussi publié sur OpenAgenda (uid 49283376, pris par le collecteur OpenAgenda) : doublons
probables, à dédoublonner au traitement (date + titre). Filtre sur le sous-titre (« conférence », « rencontre »,
« café … », « débat », « lecture » adulte) ; jeune public, ateliers, formations, jeux et projections sans débat écartés.
"""
import datetime as dt
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get_json, fiche, lancer, prix_txt, PARIS  # noqa: E402

SOURCE = "Médiathèques de Villeurbanne"
VILLES = ["lyon"]
API = "https://mediatheques.villeurbanne.fr/agenda/wp-json/eventon/events"
GARDER = re.compile(r"conf[ée]rence|rencontre|caf[ée]|d[ée]bat|table[- ]ronde|lecture[s]? (?:publique|musicale|à voix haute)|discussion|causerie", re.I)
ECARTER = re.compile(r"atelier|formation|jeux?\b|club|contes?|comptines|\d+\s*(?:mois|ans)\b", re.I)


def collect(debut, fin):
    evs = get_json(API, timeout=60).get("events", {})
    res = []
    for e in evs.values():
        if e.get("post_status") != "publish":
            continue
        try:
            s = dt.datetime.fromtimestamp(int(e["start"]), PARIS)
            fin_ev = dt.datetime.fromtimestamp(int(e["end"]), PARIS) if e.get("end") else None
        except (KeyError, ValueError, TypeError):
            continue
        if not (debut <= s.date() <= fin):
            continue
        sous = e.get("event_subtitle") or ""
        types = str(e.get("event_type")) + " " + str(e.get("event_type_2"))
        if "jeune public" in types:
            continue
        if not GARDER.search(sous) or ECARTER.search(sous):
            continue
        titre = e.get("name") or ""
        complet = bool(re.search(r"complet", titre, re.I))
        titre = re.sub(r"\s*-\s*COMPLET\s*$", "", titre, flags=re.I)
        allday = e.get("all_day_event") == "yes"
        adresse = e.get("location_address") or None
        url = e.get("learnmore_link") or e.get("permalink")
        if url and "?post_type=" in url and e.get("permalink"):
            url = e["permalink"].split("/var/")[0] + "/"
        details = e.get("details") or ""
        acces = "Complet" if complet else ("Sur inscription" if re.search(r"inscription", sous + " " + details, re.I) else None)
        img = e.get("image_url") or None
        res.append(fiche(ville="lyon", title=titre, day=s.date().isoformat(),
                         start=None if allday else s.strftime("%H:%M"),
                         end=fin_ev.strftime("%H:%M") if fin_ev and not allday else None,
                         lieu=e.get("location_name") or "Médiathèques de Villeurbanne", adresse=adresse,
                         arrondissement=None, prix=prix_txt(txt=details), acces=acces, url=url, img=img,
                         credit=SOURCE if img else None, theme=None, source=SOURCE, resume=details))
    return res


if __name__ == "__main__":
    lancer(globals())
