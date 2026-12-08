"""Bibliothèque municipale de Lyon : page agenda publique (HTML Drupal), filtrée sur
« Rencontre / conférence » (620, inclut 621 et 622) et « Projection » (626, gardée seulement avec échange ou intervenant).
La liste donne titre, date, heure, bibliothèque et visuel ; la page de l'événement donne le résumé, le prix et le crédit."""
import re
import sys
import time
import datetime as dt

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _commun import get, texte, fiche, prix_txt, lancer

SOURCE = "Bibliothèque municipale de Lyon"
VILLES = ["lyon"]
BASE = "https://www.bm-lyon.fr"
MOIS = {m: i + 1 for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
ARR = {"part-dieu": "3e", "vaise": "9e", "bachut": "8e"}
PARLE = re.compile(r"d[ée]bat|rencontre|[ée]change|discussion|conf[ée]ren|en pr[ée]sence|pr[ée]sent[ée]e? par|ciné-club|intervenant", re.I)
ENFANTS = re.compile(r"\bgones\b|petite s[ée]ance|enfant|b[ée]b[ée]|famille", re.I)


def _date(txt, debut):
    m = re.search(r"(\d{1,2})(?:er)? (%s)" % "|".join(MOIS), txt)
    if not m:
        return None
    mois = MOIS[m.group(2)]
    an = debut.year if mois >= debut.month else debut.year + 1
    return dt.date(an, mois, int(m.group(1)))


def _heures(txt):
    h = re.findall(r"(\d{1,2})h(\d{2})?", txt)
    f = lambda x: f"{int(x[0]):02d}:{x[1] or '00'}"
    return (f(h[0]) if h else None, f(h[1]) if len(h) > 1 else None)


def _arr(lieu):
    m = re.search(r"du (\d)(?:er|e)\b", lieu or "")
    if m:
        return "1er" if m.group(1) == "1" else m.group(1) + "e"
    for k, v in ARR.items():
        if k in (lieu or "").lower():
            return v
    return None


def collect(debut, fin):
    cartes = []
    for typ in ("620", "626"):
        for page in range(10):
            h = get(f"{BASE}/agenda", {"field_type_rendez_vous": typ, "field_start_date": debut.isoformat(),
                                       "field_end_date": fin.isoformat(), "page": page})
            time.sleep(1)
            blocs = re.split(r'data-component-id="bml:card-agenda"', h)[1:]
            n = 0
            for c in blocs:
                c = c.split("</article>")[0]
                href = re.search(r'href="(/agenda/[^"]+)"', c)
                if not href:
                    continue
                n += 1
                titre = re.search(r'aria-label="([^"]+)"', c)
                img = re.search(r'<img[^>]+src="([^"]+)"', c)
                labels = [texte(x) for x in re.findall(r'x-ref="label"[^>]*>(.*?)</div>', c, re.S)]
                cartes.append((typ, href.group(1), texte(titre.group(1)) if titre else None, img.group(1) if img else None, labels))
            if n < 12:
                break
    res, vus = [], set()
    for typ, href, titre, img, labels in cartes:
        if href in vus or not titre or ENFANTS.search(titre):
            continue
        vus.add(href)
        quand = next((l for l in labels if re.search(r"\d{1,2}h|\b(%s)\b" % "|".join(MOIS), l)), "")
        lieu = next((l for l in labels if l != quand), None)
        d = _date(quand, debut)
        if not d or not (debut <= d <= fin):
            continue
        start, end = _heures(quand)
        url = BASE + href
        page = get(url)
        time.sleep(1)
        corps = texte((re.search(r"<main.*?</main>", page, re.S) or [page])[0])
        corps = re.sub(r"1; \} \}\" x-init=.*?'items-center'\" >", " ", corps)
        resume = re.search(r"En quelques mots (.*?)(?: Informations complémentaires|$)", corps)
        resume = resume.group(1) if resume else None
        if typ == "626" and not PARLE.search(titre + " " + (resume or "")):
            continue
        if ENFANTS.search(corps[:600]) and not re.search(r"adulte|à partir de 1[2-8] ans", corps, re.I):
            continue
        credit = re.search(r"Voir le détail\s+(©[^©]{2,60}?)\s+En quelques mots", corps)
        if img:  # visuel original (jpg/png) plutôt que la vignette avif
            img = BASE + re.sub(r"styles/[^/]+/public/", "", img.split("?")[0]).removesuffix(".avif")
        acces = "Complet" if re.search(r"\bcomplet\b", corps[:800], re.I) else (
            "Sur inscription" if re.search(r"sur inscription|r[ée]servation", corps[:800], re.I) else (
                "Entrée libre" if re.search(r"entr[ée]e libre", corps, re.I) else None))
        res.append(fiche(ville="lyon", title=titre, day=d.isoformat(), start=start, end=end, lieu=lieu,
                         arrondissement=_arr(lieu), prix=prix_txt(txt=corps[:1500]), acces=acces, url=url, img=img,
                         credit=credit.group(1) if credit else SOURCE, source=SOURCE, resume=resume))
    return res


if __name__ == "__main__":
    lancer(globals())
