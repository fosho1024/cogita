"""myprovence.fr (Office de tourisme / Provence Tourisme) : agenda des Bouches-du-Rhône, gardé pour Marseille.

Méthode : pages de liste HTML filtrées par dates (`dates[min]`, `dates[max]`, paramètres du formulaire public ;
les facettes `f[...]` sont interdites par robots.txt et ne sont pas utilisées), JSON-LD ItemList pour repérer
les événements de Marseille, puis une requête par fiche (JSON-LD Event + bloc « opening-hours » pour les heures).
Catégories : conference-congres (tout) et projection (seulement si débat, rencontre ou intervenant).
robots.txt : Crawl-delay 1 → pause 1,2 s.
"""
import datetime as dt
import html
import json
import re
import sys
import time
import urllib.parse

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _commun import fiche, get, lancer, prix_txt, texte  # noqa: E402

SOURCE = "myprovence.fr (Office de tourisme de Marseille)"
VILLES = ["marseille"]
BASE = "https://www.myprovence.fr"
PAUSE = 1.2

MOIS = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"])}
EXCLURE = re.compile(r"\bquiz|\bf[êe]te de|jury experience|soir[ée]e dansante|\bbal\b|atelier enfant|visite guid", re.I)
PARLE = re.compile(r"d[ée]bat|rencontre|[ée]change|discussion|en pr[ée]sence|conf[ée]rence|intervenant|"
                   r"r[ée]alisat(eur|rice)|sciences et cin[ée]ma|chercheu|table ronde", re.I)


def arr_marseille(cp):
    m = re.match(r"130(\d\d)$", str(cp or "").strip())
    if not m or not 1 <= int(m.group(1)) <= 16:
        return None
    n = int(m.group(1))
    return "1er" if n == 1 else f"{n}e"


def _heure(s):
    m = re.match(r"(\d{1,2})h(\d{2})?", s)
    if not m:
        return None
    h = int(m.group(1)) % 24
    return f"{h:02d}:{m.group(2) or '00'}"


def seances(txt):
    """Bloc « opening-hours » → [(date, debut, fin, sous_titre)]. Une ligne « Jour n mois aaaa » ouvre une séance,
    les lignes suivantes (heure, sous-titre) s'y rattachent. Les plages « Du … au … » sont ignorées
    (expositions, festivals : couverts ailleurs ou sans séance précise)."""
    blocs = []
    for l in (x.strip() for x in txt.splitlines()):
        if not l:
            continue
        m = re.match(r"(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\s+(\d{1,2})(?:er)?\s+([a-zéû]+)\s+(\d{4})(.*)",
                     l, re.I)
        if m and m.group(2).lower() in MOIS:
            blocs.append([m, []])
        elif re.match(r"du\b", l, re.I):
            blocs.append([None, []])
        elif blocs:
            blocs[-1][1].append(l)
    out = []
    for m, suite in blocs:
        if not m:
            continue
        jour = dt.date(int(m.group(3)), MOIS[m.group(2).lower()], int(m.group(1)))
        heures = [l for l in suite if re.match(r"(à|À|de|De)\s+(partir de\s+)?\d{1,2}h", l)]
        reste = " ".join([m.group(4)] + heures)
        h = re.findall(r"(\d{1,2}h\d{0,2})", reste)
        debut = _heure(h[0]) if h else None
        fin = _heure(h[1]) if len(h) > 1 and re.search(r"\bde\s+\d{1,2}h\d{0,2}\s+à\s+\d", reste) else None
        if fin == "00:01":
            fin = None
        autres = [l for l in suite if l not in heures]
        sous = autres[0].rstrip(". ") if autres else None
        out.append((jour, debut, fin, sous))
    return out


def _liste(cat, debut, fin):
    """→ [(url, nom)] des événements de Marseille dans la catégorie."""
    res, p = [], 1
    while True:
        q = {"dates[min]": f"{debut.isoformat()} 00:00", "dates[max]": f"{fin.isoformat()} 23:59"}
        if p > 1:
            q["pg"] = p
        h = get(f"{BASE}/agenda/{cat}?" + urllib.parse.urlencode(q))
        time.sleep(PAUSE)
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
            try:
                d = json.loads(m.group(1))
            except ValueError:
                continue
            for g in d.get("@graph", [d]):
                if g.get("@type") != "ItemList":
                    continue
                for x in g.get("itemListElement", []):
                    loc = ((x.get("item") or {}).get("location") or {}).get("address") or {}
                    if (loc.get("addressLocality") or "").lower() == "marseille":
                        res.append((x["url"], x.get("name")))
        tot = re.findall(r"<b>\d+ SUR (\d+)</b>", h)
        if not tot or p >= int(tot[0]) or p >= 15:
            return res
        p += 1


def _credit(h, titre):
    m = re.search(r'class="media-copyright"[^>]*>(.*?)</div>', h, re.S)
    if not m:
        return None
    c = re.sub(r"\s+", " ", texte(m.group(1)).replace("©", " ")).strip()
    if titre and titre in c[3:]:
        c = c[:c.index(titre, 3)].strip()
    moitie = len(c) // 2
    if len(c) > 10 and c[:moitie].strip() == c[moitie:].strip():
        c = c[:moitie].strip()
    if len(c) > 80:
        c = c[:80].rsplit(" ", 1)[0]
    return c.strip(" -") or None


def collect(debut, fin):
    vus, fiches = set(), []
    for cat in ("conference-congres", "projection"):
        for url, nom in _liste(cat, debut, fin):
            if url in vus or "/agenda/concert/" in url or EXCLURE.search(nom or ""):
                continue
            vus.add(url)
            try:
                h = get(url)
            except RuntimeError as e:
                print("  saut :", e)
                continue
            time.sleep(PAUSE)
            ev = None
            for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
                try:
                    d = json.loads(m.group(1))
                except ValueError:
                    continue
                if d.get("@type") == "Event":
                    ev = d
            if not ev:
                continue
            desc = ev.get("description") or ""
            if cat == "projection" and not PARLE.search(nom + " " + desc):
                continue
            if EXCLURE.search(desc[:200]):
                continue
            if (ev.get("eventStatus") or "").endswith("Cancelled"):
                continue
            oh = re.search(r'<div class="opening-hours">(.*?)</div>', h, re.S)
            oh = html.unescape(re.sub(r"<br\s*/?>", "\n", oh.group(1))) if oh else ""
            adr = (ev.get("location") or {}).get("address") or {}
            img = (ev.get("image") or [None])[0] if isinstance(ev.get("image"), list) else ev.get("image")
            offre = (ev.get("offers") or {}).get("description")
            prix = prix_txt(gratuit=True if ev.get("isAccessibleForFree") else None, txt=offre)
            if not prix and offre and re.search(r"libre participation|participation libre", offre, re.I):
                prix = "Libre participation"
            acces = "Sur inscription" if re.search(r"r[ée]servation (obligatoire|conseill)|sur inscription",
                                                   desc + " " + (offre or ""), re.I) else None
            for jour, h1, h2, sous in seances(oh):
                if not debut <= jour <= fin:
                    continue
                titre = ev.get("name") or nom
                if sous and len(sous) < 160:
                    titre = f"{titre} : {sous}"
                fiches.append(fiche(ville="marseille", title=titre, day=jour.isoformat(), start=h1, end=h2,
                                    lieu=None, adresse=adr.get("streetAddress"),
                                    arrondissement=arr_marseille(adr.get("postalCode")), prix=prix, acces=acces,
                                    url=url, img=img, credit=_credit(h, ev.get("name")) or "myprovence.fr", source=SOURCE,
                                    resume=desc))
    return fiches


if __name__ == "__main__":
    lancer(globals())
