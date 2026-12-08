"""Le Petit Bulletin Lyon : recherche publique de l'agenda (HTML), rubrique « Rencontres »
(conférences, débats, lectures, rencontres et dédicaces), sur la fenêtre de dates.
Pagination : on renvoie tous les filtres avec &p=2 (le lien « ?p=2 » seul perd les filtres) ; fonction locale
avec cookies par prudence (`_commun.get` ne les garde pas).
La page de l'événement donne l'adresse et chaque date avec heure et prix. Pas d'image sur le site (ni og:image).
robots.txt : Allow /, Content-Signal search=yes, use=reference (on renvoie vers la page)."""
import http.cookiejar
import re
import sys
import time
import datetime as dt
import urllib.parse
import urllib.request

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _commun import UA, texte, fiche, prix_txt, lancer

SOURCE = "Le Petit Bulletin Lyon"
VILLES = ["lyon"]
BASE = "https://www.petit-bulletin.fr/"
MOIS = {m: i + 1 for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
ENFANTS = re.compile(r"d[èe]s \d+ ans|jeune public|enfants?\b|en famille|tout-petits", re.I)

_op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "fr-FR,fr;q=0.9"})
    for i in range(3):
        try:
            with _op.open(req, timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            err = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"GET {url} : {err}")


def _hm(x):
    h, m = x
    return f"{int(h):02d}:{m or '00'}"


def _arr(adr):
    m = re.search(r"\b6900(\d)\b", adr or "")
    return ("1er" if m.group(1) == "1" else m.group(1) + "e") if m else None


def collect(debut, fin):
    q = urllib.parse.urlencode({"thema": "animations-connaitre", "quoi": "0", "ou": "0",
                                "datedebut": debut.isoformat(), "datefin": fin.isoformat()})
    items, page, pages = [], 1, 1
    while page <= pages and page <= 10:
        h = _get(BASE + "agenda-recherche.html?" + q + (f"&p={page}" if page > 1 else ""))
        time.sleep(1.5)
        m = re.search(r"(\d+) résultats - Page \d+ sur (\d+)", h)
        if m:
            pages = int(m.group(2))
        h = h.split("à ne pas manquer")[0]
        for b in re.findall(r'<div class="blog-post montana">(.*?)</ul>', h, re.S):
            a = re.search(r'class="post-title">\s*<a href="([^"]+)">(.*?)</a>', b, re.S)
            if not a:
                continue
            rub = re.search(r'<span style="width:100%;font-size:12px[^>]*>\s*\(([^)]*)\)', b)
            exc = re.search(r'class="post-excerpt">(.*?)</p>', b, re.S)
            items.append((a.group(1), texte(a.group(2)), rub.group(1).strip() if rub else "",
                          texte(exc.group(1)) if exc else ""))
        page += 1
    res, vus = [], set()
    for url, titre, rub, exc in items:
        if url in vus or ENFANTS.search(titre + " " + exc):
            continue
        vus.add(url)
        p = _get(url)
        time.sleep(1.5)
        lieu = texte((re.search(r'<h3[^>]*class="post-title">\s*<a href="salle-[^"]*">(.*?)</a>', p, re.S) or [0, ""])[1])
        adr = texte((re.search(r"</article>\s*<h4[^>]*>(.*?)</h4>", p, re.S) or [0, ""])[1])
        adr = re.sub(r"\s*0\d(?: ?\d\d){4}\s*$", "", adr).strip(" ,")
        cp = re.search(r"\b(\d{5})\b", adr)
        if cp and not cp.group(1).startswith("69"):
            continue
        for hor in re.findall(r'<p[^>]*class="horaire-item"[^>]*>(.*?)</p>', p, re.S):
            t = texte(hor)
            d = re.search(r"(\d{1,2})(?:er)? (%s) (\d{4})" % "|".join(MOIS), t)
            if not d:
                continue
            jour = dt.date(int(d.group(3)), MOIS[d.group(2)], int(d.group(1)))
            if not (debut <= jour <= fin):
                continue
            hs = re.findall(r"(\d{1,2})h(\d{2})?", t)
            start = _hm(hs[0]) if hs else None
            end = _hm(hs[1]) if len(hs) > 1 else None
            if rub == "Rencontres et Dédicaces" and start and end:
                duree = (int(end[:2]) * 60 + int(end[3:])) - (int(start[:2]) * 60 + int(start[3:]))
                if duree >= 180 and not re.search(r"rencontre|[ée]change|discussion|lecture|conf[ée]rence", exc, re.I):
                    continue  # séance de dédicace l'après-midi, personne ne parle
            prix = prix_txt(txt=t.partition("/")[2]) if "/" in t else None
            acces = "Sur inscription" if re.search(r"sur r[ée]servation|sur inscription", t, re.I) else None
            res.append(fiche(ville="lyon", title=titre, day=jour.isoformat(), start=start, end=end, lieu=lieu or None,
                             adresse=re.sub(r",?\s*\d{5}.*$", "", adr) or None, arrondissement=_arr(adr), prix=prix,
                             acces=acces, url=url, img=None, credit=None, source=SOURCE, resume=exc or None))
    return res


if __name__ == "__main__":
    lancer(globals())
