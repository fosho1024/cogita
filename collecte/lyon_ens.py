"""ENS de Lyon : agenda public (HTML, Drupal), puis la page de chaque événement retenu pour l'heure, le lieu et le tarif.

Méthode : https://www.ens-lyon.fr/agenda?page=N (20 lignes par page, triées par date), filtre sur le type
(conférence, rencontre/débat, journée d'étude) ; « autre » seulement si le titre parle de conférence, débat, etc.
Pas d'image sur les pages de l'ENS (ni og:image ni visuel) : img None.
"""
import datetime as dt
import re
import sys
import time
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer, prix_txt  # noqa: E402

SOURCE = "ENS de Lyon"
VILLES = ["lyon"]
BASE = "https://www.ens-lyon.fr"
TYPES_OK = {"conference", "rencontre-debat", "journee-detude"}
MOTS = re.compile(r"conf[ée]rence|d[ée]bat|table ronde|rencontre|projection|lecture|cours public|causerie|dialogue", re.I)
MOIS = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"])}


def arr_lyon(cp):
    m = re.match(r"6900(\d)$", str(cp or ""))
    if not m:
        return None
    n = int(m.group(1))
    return "1er" if n == 1 else f"{n}e"


def _dates(t):
    """'Mardi 08 décembre 2026' ou 'Du lundi 23 novembre 2026 au mercredi 13 janvier 2027' → (d1, d2)."""
    ds = [dt.date(int(a), MOIS[m.lower()], int(j))
          for j, m, a in re.findall(r"(\d{1,2})(?:er)?\s+([a-zéû]+)\s+(\d{4})", t, re.I) if m.lower() in MOIS]
    if not ds:
        return None, None
    return ds[0], ds[-1]


def _heures(t):
    m = re.search(r"(\d{1,2})\s*h\s*(\d{2})?\s*(?:-|à|–)\s*(\d{1,2})\s*h\s*(\d{2})?", t)
    if m:
        return f"{int(m.group(1)):02d}:{m.group(2) or '00'}", f"{int(m.group(3)):02d}:{m.group(4) or '00'}"
    m = re.search(r"(\d{1,2})\s*h\s*(\d{2})?", t)
    if m:
        return f"{int(m.group(1)):02d}:{m.group(2) or '00'}", None
    return None, None


def collect(debut, fin):
    lignes = []
    for page in range(0, 10):
        h = get(f"{BASE}/agenda", {"page": page})
        rows = h.split("accueil-agenda-jour-c views-row")[1:]
        if not rows:
            break
        stop = False
        for r in rows:
            typ = (re.search(r"type-devenement/([a-z0-9-]+)", r) or [None, ""])[1]
            m = re.search(r'event-title">\s*<span>\s*<a href="([^"]+)"[^>]*>(.*?)</a>', r, re.S)
            if not m:
                continue
            url, titre = BASE + m.group(1), texte(m.group(2))
            dtxt = texte((re.search(r'event-date">(.*?)</div>', r, re.S) or [None, ""])[1])
            d1, d2 = _dates(dtxt)
            if not d1:
                continue
            if d1 > fin:
                stop = True
                continue
            if d2 < debut or (d2 - d1).days > 3:  # expositions et longues séries écartées
                continue
            if typ not in TYPES_OK and not (typ == "autre" and MOTS.search(titre)):
                continue
            lignes.append((url, titre, d1, d2, typ))
        if stop:
            break
        time.sleep(1)

    res = []
    for url, titre, d1, d2, typ in lignes:
        time.sleep(1)
        try:
            p = get(url)
        except Exception as e:
            print("  page illisible", url, e, file=sys.stderr)
            continue
        corps = texte(p[p.find("<main"):])
        heures = (re.search(r"Horaires (.{0,80}?) (?:Lieu|Organisateur)", corps) or [None, ""])[1]
        start, end = _heures(heures)
        lieu_txt = (re.search(r"Lieu\(x\) (.*?) (?:Intervenant|Organisateur|Langue|Description)", corps) or [None, ""])[1]
        cp = (re.search(r"\b(69\d{3})\b", lieu_txt) or [None, None])[1]
        lieu, adresse = lieu_txt, None
        m = re.match(r"(.*?)\s+(\d+[^,]*?)\s+(69\d{3})\s+(\S+)", lieu_txt)
        if m:
            lieu, adresse = m.group(1), f"{m.group(2)}, {m.group(3)} {m.group(4)}"
        if not adresse and lieu.startswith("Site Descartes"):
            adresse, cp = "15 parvis René Descartes", "69007"
        elif not adresse and lieu.startswith("Site Monod"):
            adresse, cp = "46 allée d'Italie", "69007"
        desc = (re.search(r"Description générale (.*?)(?: Gratuit| Payant| Inscription| Mots clés| Contacts)", corps) or [None, None])[1]
        prix = "Gratuit" if re.search(r"\bGratuit\b", corps[:corps.find("Contacts") if "Contacts" in corps else None]) else None
        acces = "Sur inscription" if re.search(r"\bInscription\b|S'inscrire", corps) else None
        jour = max(d1, debut)
        res.append(fiche(ville="lyon", title=titre, day=jour.isoformat(), start=start, end=end,
                         lieu=lieu or "ENS de Lyon", adresse=adresse, arrondissement=arr_lyon(cp),
                         prix=prix or prix_txt(txt=desc), acces=acces, url=url, img=None, credit=None,
                         theme=None, source=SOURCE, resume=desc))
    return res


if __name__ == "__main__":
    lancer(globals())
