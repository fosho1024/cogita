"""Académie du Climat (Paris 4e) : page agenda publique (HTML WordPress, paginée ?pg=N), puis la page de chaque
événement gardé pour l'heure exacte (lien « ajouter à Yahoo », en heure locale), le lieu et le prix.

On garde les formats où quelqu'un parle (conférence, table ronde, débat, rencontre, projection, forum/colloque).
Pas les ateliers pratiques, fresques, formations ni balades. Depuis fin novembre 2026 beaucoup d'événements sont
relocalisés (« Changement de lieu ») : on lit la nouvelle adresse dans le texte quand elle y est.
"""
import datetime as _dt
import os
import re
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, prix_txt, lancer  # noqa: E402

SOURCE = "Académie du Climat"
VILLES = ["paris"]
BASE = "https://www.academieduclimat.paris"
GARDER = re.compile(r"conf[ée]rence|table ronde|d[ée]bat|rencontre|projection|forum|colloque|talk|lecture", re.I)
JETER = re.compile(r"annul|atelier|fresque|formation|balade|visite|yoga|concert|repair|\bjeux?\b", re.I)


def _cartes(h):
    for c in re.split(r'class="post post--event', h)[1:]:
        a = re.search(r'<h3 class="card-[a-z]+-title">\s*<a href="([^"]+)">(.*?)</a>', c, re.S)
        if not a:
            continue
        tag = re.search(r'class="tag-term-item">(.*?)</p>', c, re.S)
        img = re.search(r'<img\s+src="([^"]+)"', c)
        avec = re.search(r'class="card-[a-z]+-(?:info|organizer)">(.*?)</p>', c, re.S)
        yield {"url": a.group(1), "titre": texte(a.group(2)), "tag": texte(tag.group(1)) if tag else "",
               "img": img.group(1) if img else None, "avec": texte(avec.group(1)) if avec else ""}


def _nouveau_lieu(txt):
    m = re.search(r"(?:se tenir|se tienir|aura lieu|se déroulera|se tiendra|accueilli[e]? par|relocalisée?)\s+(?:à|au|aux|chez|dans)\s+"
                  r"(?:la |le |l['’])?(.{3,140}?(?:Paris\s*\d{1,2}(?:e|er|ème)?|750\d\d))", txt, re.I)
    if not m:
        return None, None, None
    s = m.group(1)
    arr = re.search(r"750(\d\d)|Paris\s*(\d{1,2})", s)
    n = int(arr.group(1) or arr.group(2)) if arr else None
    parts = re.split(r",\s*(?=\d)", s, 1)
    lieu = parts[0].strip(" ,")
    adresse = re.sub(r"\s*(Paris\s*\d{1,2}(e|er|ème)?|750\d\d.*)$", "", parts[1]).strip(" ,") if len(parts) > 1 else None
    return lieu, adresse, ("1er" if n == 1 else f"{n}e") if n else None


def collect(debut, fin):
    cartes, vus = [], set()
    for pg in range(0, 30):
        h = get(BASE + "/agenda/", {"pg": pg})
        lot = [c for c in _cartes(h) if c["url"] not in vus]
        if not lot:
            break
        for c in lot:
            vus.add(c["url"])
            cartes.append(c)
        time.sleep(0.5)
    res = []
    for c in cartes:
        if JETER.search(c["tag"]) or JETER.search(c["titre"]) or not (GARDER.search(c["tag"]) or GARDER.search(c["titre"])):
            continue
        try:
            p = get(c["url"])
        except Exception:
            continue
        time.sleep(0.4)
        # Le fichier iCal intégré décale l'heure (19h affichée = 17:00Z) : on prend le lien Yahoo, en heure locale.
        y = re.search(r'calendar\.yahoo\.com/\?[^"]*?ST=(\d{8})T(\d{4})\d*&(?:amp;)?ET=(\d{8})T(\d{4})', p)
        if not y:
            continue
        jour = _dt.date(int(y.group(1)[:4]), int(y.group(1)[4:6]), int(y.group(1)[6:]))
        if not (debut <= jour <= fin):
            continue
        h1, h2 = y.group(2), y.group(4)
        start = f"{h1[:2]}:{h1[2:]}"
        end = f"{h2[:2]}:{h2[2:]}" if y.group(3) == y.group(1) else None
        loc = re.search(r'calendar\.yahoo\.com/\?[^"]*?in_loc=([^"&]*)', p)
        loc = urllib.parse.unquote(loc.group(1)).strip() if loc else ""
        corps = texte(p[p.find("<main"):])
        info = re.search(r"Infos pratiques(.*?)Ajouter à mon agenda", corps)
        info = info.group(1) if info else ""
        lieu, adresse, arr = "Académie du Climat", "2 place Baudoyer", "4e"
        if "Changement de lieu" in info or (loc and "Baudoyer" not in loc and "Académie" not in loc):
            l2, a2, r2 = _nouveau_lieu(corps)
            if l2:
                lieu, adresse, arr = l2, a2, r2
            elif loc and "retrouver" not in loc:
                m = re.match(r"(.+?),\s*(\d.+?)\s*-\s*Paris\s*(\d{1,2})", loc)
                lieu, adresse, arr = (m.group(1), m.group(2), ("1er" if m.group(3) == "1" else m.group(3) + "e")) if m \
                    else (loc, None, None)
            else:
                lieu, adresse, arr = "Lieu changé (voir la page)", None, None
        acces = None
        if re.search(r"inscription (obligatoire|recommandée|conseillée)|sur inscription", info, re.I):
            acces = "Sur inscription"
        elif re.search(r"complet", info, re.I):
            acces = "Complet"
        elif re.search(r"accès libre|entrée libre", info, re.I):
            acces = "Entrée libre"
        res.append(fiche(ville="paris", title=c["titre"], day=jour.isoformat(), start=start, end=end,
                         lieu=lieu, adresse=adresse, arrondissement=arr, prix=prix_txt(txt=info), acces=acces,
                         url=c["url"], img=c["img"], credit=SOURCE, source=SOURCE,
                         resume=(c["tag"] + (f" · {c['avec']}" if c["avec"] else "")) or None))
    return res


if __name__ == "__main__":
    lancer(globals())
