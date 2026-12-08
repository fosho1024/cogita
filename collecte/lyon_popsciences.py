"""Pop'Sciences (Université de Lyon) : page agenda publique (HTML WordPress, 6 événements par page, triés par date).
La liste donne date, lieu avec adresse et vignette ; la page de l'événement donne le type, l'heure et le texte.
L'agenda couvre toute la région : on garde seulement les lieux en 69 (Lyon et métropole)."""
import re
import sys
import time
import datetime as dt

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _commun import get, texte, fiche, prix_txt, lancer

SOURCE = "Pop'Sciences (Université de Lyon)"
VILLES = ["lyon"]
BASE = "https://popsciences.universite-lyon.fr/agenda/"
MOIS = {m: i + 1 for i, m in enumerate("jan fév mar avr mai juin juil aoû sep oct nov déc".split())}
MOIS_LONG = {m: i + 1 for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
PARLE = re.compile(r"conf[ée]rence|rencontre|d[ée]bat|table ronde|projection|caf[ée]|bar des sciences|cours|lecture|"
                   r"soir[ée]e|discussion|forum|colloque|s[ée]minaire|apéro|talk|pr[ée]sentation", re.I)
PAS = re.compile(r"exposition|atelier|visite|spectacle|appel|jeu|concours|[ée]tude|formation|stage", re.I)


def _jm(bloc, debut):
    s = re.findall(r"<span>\s*(\d{1,2})\s*</span>\s*<span>\s*([^<\s]+)\s*</span>", bloc)
    out = []
    for j, m in s:
        mois = MOIS.get(m.lower()[:4].rstrip(".")) or MOIS.get(m.lower()[:3])
        if mois:
            an = debut.year if mois >= debut.month else debut.year + 1
            out.append(dt.date(an, mois, int(j)))
    return out


def _arr(adr):
    m = re.search(r"\b6900(\d)\b", adr or "")
    if m:
        return "1er" if m.group(1) == "1" else m.group(1) + "e"
    m = re.search(r"Lyon (\d)(?:er|e|ème)\b", adr or "")
    if m:
        return "1er" if m.group(1) == "1" else m.group(1) + "e"
    return None


def collect(debut, fin):
    cartes, page = [], 1
    while page <= 25:
        h = get(BASE if page == 1 else f"{BASE}page/{page}/")
        time.sleep(1)
        blocs = re.findall(r'<figure class="bloc-agenda.*?</figure>', h, re.S)
        if not blocs:
            break
        trop_loin = False
        for b in blocs:
            href = re.search(r'href="([^"]+)"', b).group(1)
            dates = _jm(b, debut)
            if not dates:
                continue
            if dates[0] > fin:
                trop_loin = True
                continue
            img = re.search(r'<img[^>]+src="([^"]+)"', b)
            loc = re.search(r'class="localisation">(.*?)</div>', b, re.S)
            them = re.search(r'class="thematiques[^"]*">(.*?)</span>', b, re.S)
            cartes.append((href, dates, img.group(1) if img else None, texte(loc.group(1)) if loc else "",
                           texte(them.group(1)) if them else ""))
        if trop_loin:
            break
        page += 1
    res = []
    for href, dates, img, loc, them in cartes:
        if len(dates) > 1 and dates[1] != dates[0]:
            continue  # étalé sur plusieurs jours (expo, étude, appel) : pas une séance datée
        if not (debut <= dates[0] <= fin):
            continue
        cp = re.search(r"\b(\d{5})\b", loc)
        if cp and not cp.group(1).startswith("69"):
            continue
        if not cp and not re.search(r"lyon|villeurbanne|bron|vaulx|vénissieux|caluire|écully", loc, re.I):
            continue
        p = get(href)
        time.sleep(1)
        typ = texte((re.search(r'class="header-type">(.*?)</p>', p, re.S) or [None, ""])[1])
        titre = texte((re.search(r"<h1><span>[^<]*</span>(.*?)</h1>", p, re.S) or [None, ""])[1])
        if not titre:
            continue
        if not PARLE.search(typ + " " + titre) or (PAS.search(typ) and not PARLE.search(typ)):
            continue
        date_txt = texte((re.search(r'<p class="date">(.*?)</p>', p, re.S) or [None, ""])[1])
        hs = re.findall(r"(\d{1,2})h(\d{2})?", date_txt)
        start = f"{int(hs[0][0]):02d}:{hs[0][1] or '00'}" if hs else None
        end = f"{int(hs[1][0]):02d}:{hs[1][1] or '00'}" if len(hs) > 1 else None
        corps = texte((re.search(r"</h1>(.*?)</article>", p, re.S) or [None, ""])[1])
        lieu, _, adresse = loc.partition(",")
        adresse = re.sub(r",?\s*France$", "", adresse).strip() or None
        image = re.sub(r"-\d+x\d+(\.\w+)$", r"\1", img) if img else None
        res.append(fiche(ville="lyon", title=titre, day=dates[0].isoformat(), start=start, end=end, lieu=lieu.strip(),
                         adresse=adresse, arrondissement=_arr(loc), prix=prix_txt(txt=corps),
                         acces="Sur inscription" if re.search(r"sur inscription|inscription obligatoire|r[ée]servation (obligatoire|conseillée)", corps, re.I) else None,
                         url=href, img=image, credit=SOURCE, source=SOURCE, resume=corps[:400] or None))
    return res


if __name__ == "__main__":
    lancer(globals())
