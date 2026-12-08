"""Ville de Lyon (lyon.fr) : page agenda publique (HTML Drupal), catégories « Conférence » et « Livre »
sur la fenêtre de dates. Une page d'événement peut porter un cycle (h2 + « Le 2 décembre à 18h30 ») :
une fiche par séance dans la fenêtre. Visuel et crédit lus sur la page (pas d'og:image)."""
import re
import sys
import time
import datetime as dt

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _commun import get, texte, fiche, prix_txt, lancer

SOURCE = "Ville de Lyon (lyon.fr)"
VILLES = ["lyon"]
BASE = "https://www.lyon.fr"
CATS = {"1812": "Conférence", "1837": "Livre"}
MOIS = {m: i + 1 for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
RX_D = r"(\d{1,2})(?:er)? (%s)(?: (\d{4}))?" % "|".join(MOIS)
PARLE = re.compile(r"conf[ée]rence|rencontre|d[ée]bat|table ronde|lecture|discussion|dialogue|causerie|"
                   r"projection|cours public|en pr[ée]sence|avec [A-ZÉ][a-zé]+ [A-ZÉ]", re.I)

ENFANTS = re.compile(r"\d+-\d+ ans|pour les enfants|jeune public|boum", re.I)


def _jour(j, m, a, debut):
    mois = MOIS[m]
    an = int(a) if a else (debut.year if mois >= debut.month else debut.year + 1)
    return dt.date(an, mois, int(j))


def _heures(t):
    hs = re.findall(r"(\d{1,2})\s?h\s?(\d{2})?", t)
    f = lambda x: f"{int(x[0]):02d}:{x[1] or '00'}"
    return (f(hs[0]) if hs else None, f(hs[1]) if len(hs) > 1 and re.search(r"\bde\b.*\bà\b", t, re.I) else None)


def collect(debut, fin):
    urls = []
    for cat in CATS:
        for page in range(5):
            h = get(f"{BASE}/agenda", {"field_main_category": cat, "items_per_page": 27, "page": page,
                                       "field_date_evenement_debut": debut.isoformat(),
                                       "field_date_evenement_fin_1": fin.isoformat()})
            time.sleep(1)
            liens = [u for u in dict.fromkeys(re.findall(r'href="(/evenement/[^"#?]+)"', h)) if u not in urls]
            urls += liens
            if len(liens) < 27:
                break
    res = []
    for u in urls:
        url = BASE + u
        h = re.sub(r"<svg.*?</svg>", "", get(url), flags=re.S)
        time.sleep(1)
        titre = texte((re.search(r"<h1>(.*?)</h1>", h, re.S) or [0, ""])[1])
        quand = texte((re.search(r'<div class="date">(.*?)</div>', h, re.S) or [0, ""])[1])
        lieu = re.search(r'class="event-places" title="([^"]+)"', h)
        lieu = texte(lieu.group(1)) if lieu else None
        fig = re.search(r'<div class="BLOC-image">\s*<figure[^>]*aria-label="([^"]*)"(.*?)</figure>', h, re.S)
        img = credit = None
        if fig:
            m = re.search(r'<img[^>]+src="([^"]+)"', fig.group(2))
            img = BASE + m.group(1) if m and m.group(1).startswith("/") else (m.group(1) if m else None)
            credit = texte(fig.group(1)).strip() if texte(fig.group(1)).strip() not in ("©", "") else None
        corps_html = (re.search(r'Accroche détaillée(.*?)(?:<footer|class="region region-footer)', h, re.S) or [0, h])[1]
        corps = texte(corps_html)
        if not PARLE.search(titre + " " + corps[:1500]) or ENFANTS.search(corps[:600]):
            continue
        infos = texte(h).partition("Infos pratiques")[2][:600]
        adr = re.search(r"(\d+[^,]{3,60}?) (69\d{3}) ", infos)
        arr = None
        if adr and adr.group(2).startswith("6900"):
            arr = "1er" if adr.group(2) == "69001" else adr.group(2)[-1] + "e"
        commun = dict(ville="lyon", lieu=lieu, adresse=adr.group(1) if adr else None, arrondissement=arr, url=url, img=img, credit=credit or SOURCE, source=SOURCE,
                      prix=prix_txt(txt=corps), acces="Sur inscription" if re.search(r"sur inscription|r[ée]servation (obligatoire|conseill[ée]e)", corps, re.I) else None)
        seances = re.findall(r"<h2[^>]*>(.*?)</h2>\s*<p>\s*<strong>\s*(Le [^<]+)</strong>", corps_html, re.S)
        if seances:
            for st, sq in seances:
                d = re.search(RX_D, sq)
                if not d:
                    continue
                jour = _jour(*d.groups(), debut)
                if debut <= jour <= fin:
                    s, e = _heures(sq)
                    res.append(fiche(title=texte(st), day=jour.isoformat(), start=s, end=e,
                                     resume=f"{titre}. " + corps[:250], **commun))
            continue
        d = re.match(r"Le " + RX_D, quand)
        if not d:
            continue  # « Du … au … » sans séances lisibles : on ne devine pas la date
        jour = _jour(*d.groups(), debut)
        if not (debut <= jour <= fin):
            continue
        hor = re.search(r"(?:de|à|dès)\s\d{1,2}\s?h[^.<]{0,30}", infos.partition("Equipement")[0], re.I) or \
            re.search(r"(?:de|à|dès)\s\d{1,2}\s?h[^.<]{0,30}", corps, re.I)
        s, e = _heures(hor.group(0)) if hor else (None, None)
        res.append(fiche(title=titre, day=jour.isoformat(), start=s, end=e, resume=corps[:300], **commun))
    return res


if __name__ == "__main__":
    lancer(globals())
