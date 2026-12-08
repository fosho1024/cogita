"""Bpi (Bibliothèque publique d'information) : API JSON publique WordPress d'agenda.bpi.fr (/wp-json/wp/v2/event).

Types gardés (champ ACF event_type, ids lus le 08/12/2026) : 46 rencontre, 970 masterclasse, 122 projection
seulement si le texte annonce un intervenant (en présence, rencontre, débat…). Écartés : ateliers (69),
découvertes des ressources (99), événements divers (17 : concerts, jeux vidéo en direct).
"""
import datetime as dt
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import html
from _commun import get, get_json, texte, prix_txt, fiche, lancer  # noqa: E402

SOURCE = "Bpi"
VILLES = ["paris"]
API = "https://agenda.bpi.fr/wp-json/wp/v2/event"
RENCONTRE, MASTERCLASSE, PROJECTION = 46, 970, 122
CHAMPS = "id,link,title,content,featured_media,acf.event_type,acf.event_date_hour,acf.event_location.post_title," \
         "acf.event_sub_title,acf.event_thumbnail,acf.event_access_condition,acf.event_resume.summary_diary"
# Adresses des lieux qui reviennent (les autres : nom seul)
LIEUX = {
    # pendant les travaux du Centre Pompidou, la Bpi est installée au 40 avenue des Terroirs de France (12e)
    "bpi": ("Bpi", "40 avenue des Terroirs de France", "12e"),
    "mk2 bibliothèque": ("mk2 Bibliothèque", "128-162 avenue de France", "13e"),
    "forum des images": ("Forum des images", "2 rue du Cinéma, Forum des Halles", "1er"),
    "centre wallonie bruxelles": ("Centre Wallonie-Bruxelles", "46 rue Quincampoix", "4e"),
    "ircam": ("Ircam", "1 place Igor-Stravinsky", "4e"),
}
INTERVENANT = re.compile(r"en présence|rencontre|débat|discussion|présentée? par|échange avec|suivie? d", re.I)


def _lieu(nom):
    n = (nom or "").lower()
    if "varan" in n:
        return "Ateliers Varan", "6 impasse de Mont-Louis", "11e"
    if not n or n.startswith(("entrée de la bpi", "bpi", "atelier ", "petite salle", "grande salle", "salle")):
        return LIEUX["bpi"][0] + (f", {nom}" if nom and not n.startswith(("entrée", "bpi")) else ""), *LIEUX["bpi"][1:]
    for k, v in LIEUX.items():
        if k in n.replace("-", " "):
            return v
    return nom, None, None


def _condition(url):
    """Ligne « conditions d'accès » de la page (sous le lien iCal / Outlook)."""
    try:
        b = re.sub(r"<(script|style|svg)[^>]*>.*?</\1>", "", get(url), flags=re.S)
    except RuntimeError:
        return None
    L = [x.strip() for x in html.unescape(re.sub(r"<[^>]+>", "\n", b)).split("\n") if x.strip()]
    i = L.index("iCal / Outlook") if "iCal / Outlook" in L else -1
    if i < 0:
        return None
    return " ".join(x for x in L[i + 1:i + 10] if re.search(r"entrée|tarif|€|gratuit|inscription|billet|complet", x, re.I))


def collect(debut, fin):
    res = []
    depuis = (debut - dt.timedelta(days=300)).isoformat() + "T00:00:00"
    page = 1
    while True:
        try:
            lot = get_json(API, {"per_page": 100, "page": page, "modified_after": depuis, "_fields": CHAMPS})
        except RuntimeError:
            break  # au-delà de la dernière page, WordPress répond 400
        if not lot:
            break
        for e in lot:
            a = e.get("acf") or {}
            typ = a.get("event_type")
            if typ not in (RENCONTRE, MASTERCLASSE, PROJECTION):
                continue
            dh = a.get("event_date_hour") or {}
            if not dh.get("start_date_event"):
                continue
            d0 = dt.datetime.fromisoformat(dh["start_date_event"])
            if not (debut <= d0.date() <= fin):
                continue
            d1 = dt.datetime.fromisoformat(dh["end_date_event"]) if dh.get("end_date_event") else None
            corps = texte((a.get("event_resume") or {}).get("summary_diary")) + " " + texte(e["content"]["rendered"])
            if typ == PROJECTION and not INTERVENANT.search(corps + " " + (a.get("event_sub_title") or "")):
                continue
            nom_lieu = (a.get("event_location") or {}).get("post_title") if isinstance(a.get("event_location"), dict) else None
            if nom_lieu and "en ligne" == nom_lieu.lower().strip():
                continue
            lieu, adresse, arr = _lieu(nom_lieu)
            cond = _condition(e["link"]) or texte(a.get("event_access_condition"))
            time.sleep(0.3)
            prix = "Gratuit" if re.search(r"entrée (libre|gratuite)|gratuit", cond, re.I) else prix_txt(txt=cond)
            acces = ("Complet" if re.search(r"complet", cond, re.I) else
                     "Sur inscription" if re.search(r"sur inscription", cond, re.I) else "Entrée libre" if re.search(r"entrée libre", cond, re.I) else
                     "Sur inscription" if re.search(r"inscription|réservation", cond, re.I) else None)
            titre = texte(e["title"]["rendered"])
            if a.get("event_sub_title") and typ != PROJECTION:
                titre += f" : {texte(a['event_sub_title'])}" if len(a["event_sub_title"]) < 90 else ""
            res.append(fiche(ville="paris", title=titre, day=d0.date().isoformat(), start=d0.strftime("%H:%M"),
                             end=d1.strftime("%H:%M") if d1 else None, lieu=lieu, adresse=adresse, arrondissement=arr,
                             prix=prix, acces=acces, url=e["link"], img=a.get("event_thumbnail") or None,
                             credit=SOURCE, theme="cinema" if typ == PROJECTION else None, source=SOURCE,
                             resume=corps.strip() or None))
        page += 1
        time.sleep(0.5)
    return res


if __name__ == "__main__":
    lancer(globals())
