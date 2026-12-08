"""Institut Lumière (Lyon 8e) : calendrier mensuel public (HTML, une page par mois : /calendrier puis
/calendrier-des-seances-de-<mois>-<année>). On garde seulement les séances où quelqu'un parle : conférence,
ciné-conférence, séance « présentée par », « en présence de », « animé par », « commentés », rencontre, débat.
Le visuel vient de la page liée (1 requête par page distincte)."""
import re
import sys
import time
import datetime as dt

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _commun import get, texte, fiche, lancer

SOURCE = "Institut Lumière"
VILLES = ["lyon"]
BASE = "https://www.institut-lumiere.org"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
PARLE = re.compile(r"conf[ée]rence|pr[ée]sent[ée]e? par|en pr[ée]sence|anim[ée]e? par|comment[ée]s?\b|rencontre|"
                   r"d[ée]bat|dialogue|masterclass|le[çc]on de cin[ée]ma", re.I)
ENFANTS = re.compile(r"tout-petits|enfants|cin[ée]matokid|jeune public", re.I)


def _pages(debut, fin):
    urls, d = [BASE + "/calendrier"], debut.replace(day=1)
    while True:
        d = (d + dt.timedelta(days=32)).replace(day=1)
        if d > fin:
            return urls
        urls.append(f"{BASE}/calendrier-des-seances-de-{MOIS[d.month - 1].replace('é', 'e').replace('û', 'u')}-{d.year}")


def collect(debut, fin):
    seances = []
    for page in _pages(debut, fin):
        try:
            h = get(page)
        except RuntimeError:
            continue  # mois pas encore publié
        time.sleep(1)
        an = re.search(r"Calendrier cinéma de \w+ (\d{4})", h)
        for bloc in re.split(r'<div class="my-8 vc-block-calendar">', h)[1:]:
            j = re.search(r"<h2[^>]*>\s*\w+ (\d{1,2})(?:er)? (%s)\s*</h2>" % "|".join(MOIS), bloc)
            if not j:
                continue
            mois = MOIS.index(j.group(2)) + 1
            annee = debut.year if mois >= debut.month else debut.year + 1
            jour = dt.date(annee, mois, int(j.group(1)))
            if not (debut <= jour <= fin):
                continue
            for art in re.findall(r"<article[^>]*>(.*?)</article>", bloc, re.S):
                contexte, lignes = [], []
                art = art[art.find("<p"):] if "<p" in art else art
                for l in re.split(r"<br\s*/?>|</p>\s*<p[^>]*>", art):
                    hm = re.match(r"\s*(?:<p[^>]*>)?\s*<strong>\s*(\d{1,2})h(\d{2})?\s*</strong>(.*)", l, re.S)
                    if hm:
                        lignes.append((f"{int(hm.group(1)):02d}:{hm.group(2) or '00'}", hm.group(3)))
                    elif texte(l):
                        contexte.append(l)
                ctx = texte(" ".join(contexte))
                for hhmm, l in lignes:
                    tl = texte(l)
                    if ENFANTS.search(tl + " " + ctx) or not PARLE.search(tl + " " + ctx):
                        continue
                    a = re.search(r'<a href="([^"]+)"[^>]*>(.*?)</a>', l, re.S)
                    url = a.group(1) if a else (re.search(r'<a href="([^"]+)"', " ".join(contexte)) or [None, None])[1]
                    titre = texte(a.group(2)) if a else tl
                    if titre.isupper() and len(titre) < 25:  # « AVANT-PREMIÈRE » : on ajoute le film
                        autre = [texte(x) for x in re.findall(r"<a [^>]*>(.*?)</a>", " ".join(contexte), re.S)]
                        autre = [x for x in autre if x and x != titre]
                        if autre:
                            titre = f"{titre.capitalize()} : {autre[0]}"
                    if not url:
                        continue
                    seances.append(dict(day=jour.isoformat(), start=hhmm, title=titre, url=url,
                                        resume=(ctx + " " + tl).strip()))
    imgs, res = {}, []
    for s in seances:
        u, _, ancre = s["url"].partition("#")
        if u not in imgs:
            try:
                imgs[u] = re.findall(r'src="(https://www.institut-lumiere.org/storage/[^"]+\.(?:jpe?g|png|webp))"', get(u))
            except RuntimeError:
                imgs[u] = []
            time.sleep(1)
        if ancre:  # page de cycle : seulement le visuel du film, sinon rien
            mots = [m for m in ancre.split("-") if len(m) > 4]
            img = next((i for i in imgs[u] if any(m in i.lower() for m in mots)), None)
        else:
            img = imgs[u][0] if imgs[u] else None
        lieu = "Villa Lumière" if "Villa Lumière" in s["resume"] else "Institut Lumière (Hangar du Premier-Film)"
        res.append(fiche(ville="lyon", lieu=lieu, adresse="25 rue du Premier-Film", arrondissement="8e",
                         img=img, credit=SOURCE, source=SOURCE, theme="cinema", **s))
    return res


if __name__ == "__main__":
    lancer(globals())
