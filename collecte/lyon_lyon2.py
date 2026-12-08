"""Université Lumière Lyon 2 : agenda des manifestations scientifiques (page publique HTML, cartes avec date,
titre, campus et photo). La page de l'événement donne le titre entier, la date, le lieu, l'heure et le texte.
On garde rencontres, conférences, présentations d'ouvrage, apéros de livre, tables rondes ; pas les séminaires,
colloques, journées d'étude, expositions, congrès. Une seule date (« Le … ») : les « Du … au … » sont écartés."""
import re
import sys
import time
import datetime as dt

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _commun import get, texte, og_image, fiche, prix_txt, lancer

SOURCE = "Université Lumière Lyon 2"
VILLES = ["lyon"]
BASE = "https://www.univ-lyon2.fr/recherche/agenda-scientifique"
MOIS = {m: i + 1 for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
PAS = re.compile(r"s[ée]minaire|colloque|journ[ée]e d.[ée]tude|workshop|exposition|congr[èe]s|soutenance|appel|doctorales?", re.I)
PARLE = re.compile(r"conf[ée]rence|rencontre|pr[ée]sentation de l.ouvrage|ap[ée]ro|table ronde|d[ée]bat|dialogue|discussion|cycle", re.I)
CAMPUS = {"berges du rhône": "7e"}


def collect(debut, fin):
    h = get(BASE)
    res, vus = [], set()
    for bloc in re.findall(r'<div class="agenda-item__contents">(.*?)</div>\s*</div>', h, re.S):
        dates = texte((re.search(r'agenda-item__dates">(.*?)</div>', bloc, re.S) or [0, ""])[1])
        a = re.search(r'<a href="(%s/[^"]+)"' % re.escape(BASE), bloc)
        d = re.match(r"Le (\d{1,2})(?:er)? (%s) (\d{4})" % "|".join(MOIS), dates)
        if not a or not d or a.group(1) in vus:
            continue
        vus.add(a.group(1))
        jour = dt.date(int(d.group(3)), MOIS[d.group(2)], int(d.group(1)))
        if not (debut <= jour <= fin):
            continue
        p = get(a.group(1))
        time.sleep(1)
        titre = texte((re.search(r"<h1[^>]*>(.*?)</h1>", p, re.S) or [0, ""])[1])
        lieu = texte(re.sub(r"<svg.*?</svg>", "", (re.search(r'class="actualite-lieu"[^>]*>(.*?)</div>', p, re.S) or [0, ""])[1], flags=re.S))
        cpl = texte(re.sub(r"<svg.*?</svg>|<\?xml.*?\?>|<!DOCTYPE[^>]*>", "", (re.search(r'class="actualite-complement-date"[^>]*>(.*?)</div>', p, re.S) or [0, ""])[1], flags=re.S))
        corps = texte((re.search(r'class="contenu__interieur">(.*?)(?:<footer|class="bloc-partage|Partager cette page)', p, re.S) or [0, p])[1])
        if PAS.search(titre) or not PARLE.search(titre + " " + corps[:800]):
            continue
        hs = re.findall(r"(\d{1,2})h(\d{2})?", cpl)
        if cpl.startswith("du ") or not hs:  # cycle : on cherche la séance du jour dans le texte
            m = re.search(r"%s %s[^.]{0,80}?(\d{1,2})\s?h\s?(\d{2})?" % (d.group(1), d.group(2)), corps)
            hs = [m.groups()] if m else []
        f = lambda x: f"{int(x[0]):02d}:{x[1] or '00'}"
        res.append(fiche(ville="lyon", title=titre, day=jour.isoformat(), start=f(hs[0]) if hs else None,
                         end=f(hs[1]) if len(hs) > 1 else None, lieu=lieu or None,
                         arrondissement=next((v for k, v in CAMPUS.items() if k in lieu.lower()), None),
                         prix=prix_txt(txt=corps), acces="Sur inscription" if re.search(r"inscription", corps, re.I) else None,
                         url=a.group(1), img=og_image(p), credit=SOURCE, source=SOURCE,
                         resume=re.sub(r"^.*?Mis à jour le \d+ \w+ \d{4}\s*", "", corps)[:300]))
    return res


if __name__ == "__main__":
    lancer(globals())
