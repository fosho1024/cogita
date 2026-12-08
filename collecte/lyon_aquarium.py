"""Aquarium ciné-café (Lyon 4e) : page publique /programme/ (HTML WordPress Avada).
Chaque carte donne le lien, l'affiche (« 14 déc_… ») et le titre ; le formulaire de réservation de la même page donne
« titre • lundi 14 décembre à 20h30 ». La page de l'événement dit s'il y a une rencontre ou un débat.
On garde seulement les soirées où quelqu'un parle (rencontre, débat, en présence, échange, table ronde)."""
import re
import sys
import time
import datetime as dt
import unicodedata

sys.path.insert(0, __import__("os").path.dirname(__file__))
from _commun import get, texte, og_image, fiche, prix_txt, lancer

SOURCE = "Aquarium ciné-café"
VILLES = ["lyon"]
BASE = "https://aquarium-cine-cafe.fr"
MOIS = {m: i + 1 for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
COURT = {"janv": 1, "fév": 2, "févr": 2, "mars": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "août": 8, "sept": 9, "oct": 10, "nov": 11, "déc": 12}
PARLE = re.compile(r"\brencontres?\b|d[ée]bat|en pr[ée]sence|[ée]chang\w* avec (?:le|la|les) (?:public|r[ée]alisat|invit)|"
                   r"table ronde|discussion avec|conf[ée]rence|intervenant|suivie? d'un", re.I)


def _cle(s):
    s = unicodedata.normalize("NFKD", texte(s).lower().replace("’", " ")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def collect(debut, fin):
    h = get(BASE + "/programme/")
    horaires = {}
    for o in re.findall(r'<option value="([^"]+ • [^"]+)"', h):
        titre, _, quand = texte(o).rpartition(" • ")
        horaires[_cle(titre.rpartition(":")[2] or titre)] = quand
    res, vus = [], set()
    for lien, alt, bloc in re.findall(r'<a class="fusion-no-lightbox" href="([^"]+)"[^>]*aria-label="([^"]*)">(.*?)</h5>', h, re.S):
        if lien in vus or not lien.startswith(BASE):
            continue
        vus.add(lien)
        titre = texte((re.search(r"<h5[^>]*>(.*)", bloc, re.S) or [0, ""])[1])
        typ = texte((re.search(r"<h6[^>]*>(.*?)</h6>", bloc, re.S) or [0, ""])[1])
        quand = next((v for k, v in horaires.items() if k and k in _cle(titre)), "")
        d = re.match(r"(\d{1,2}) ([a-zéû]+)", alt)
        if d and d.group(2) in COURT:
            mois = COURT[d.group(2)]
        else:
            d = re.search(r"(\d{1,2}) (%s)" % "|".join(MOIS), quand)
            if not d:
                continue
            mois = MOIS[d.group(2)]
        jour = dt.date(debut.year if mois >= debut.month else debut.year + 1, mois, int(d.group(1)))
        if not (debut <= jour <= fin) or re.search(r"jeux|spectacle|quizz?|gamer", typ + " " + titre, re.I):
            continue
        p = get(lien)
        time.sleep(1)
        corps = texte(re.sub(r"<form.*?</form>", " ", (re.search(r"<main.*?</main>", p, re.S) or [p])[0], flags=re.S))
        if not PARLE.search(corps):
            continue
        hm = re.search(r"(\d{1,2})h(\d{2})?", quand) or re.search(r"%s[^.]{0,30}?(\d{1,2})h(\d{2})?" % d.group(1), corps)
        img = re.search(r'<img[^>]+src="([^"]+)"', bloc)
        res.append(fiche(ville="lyon", title=f"{titre} ({typ})" if typ and typ.lower() not in titre.lower() else titre,
                         day=jour.isoformat(), start=f"{int(hm.group(1)):02d}:{hm.group(2) or '00'}" if hm else None,
                         lieu="Aquarium ciné-café", adresse="10 rue Dumont", arrondissement="4e",  # adresse lue en pied de page
                         prix=prix_txt(txt=corps[-600:]), url=lien, img=og_image(p) or (img.group(1) if img else None),
                         credit=SOURCE, source=SOURCE, theme="cinema",
                         resume=re.sub(r"^.*?\+00:00\s*", "", corps)[:300]))
    return res


if __name__ == "__main__":
    lancer(globals())
