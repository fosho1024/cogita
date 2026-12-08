"""Cinémathèque française : calendrier mensuel public (HTML, /calendrier/MM-AAAA), puis la page de chaque séance
retenue (salle, heure de fin, visuel).

Gardées : séances présentées, dialogues, rencontres, conférences, cours, séances en présence d'invités.
Le prix n'est pas affiché sur les pages de séance : laissé vide.
"""
import datetime as dt
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer  # noqa: E402

SOURCE = "Cinémathèque française"
VILLES = ["paris"]
BASE = "https://www.cinematheque.fr"
ADRESSE = "51 rue de Bercy"
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]
PARLE = re.compile(r"présentée? par|dialogue|rencontre|conférence|\bcours\b|en présence|leçon|table ronde|débat|"
                   r"masterclass|discussion|lecture", re.I)
SALLES = {"HL": "salle Henri Langlois", "GF": "salle Georges Franju", "JE": "salle Jean Epstein"}


def _mois_a_lire(debut, fin):
    d = debut.replace(day=1)
    while d <= fin:
        yield d
        d = (d + dt.timedelta(days=32)).replace(day=1)


def _seances(page):
    """Parcourt le calendrier dans l'ordre : titres de jour <h2> puis blocs <a href=".../seance/ID">."""
    jour = None
    rx = re.compile(r'<h2[^>]*>\s*(?:<span[^>]*>[^<]*</span>)?\s*(\d{1,2}) ([a-zéû]+) (\d{4})\s*</h2>'
                    r'|<a href="https://www\.cinematheque\.fr/seance/(\d+)"[^>]*>(.*?)</a>', re.S)
    for m in rx.finditer(page):
        if m.group(1):
            jour = dt.date(int(m.group(3)), MOIS.index(m.group(2)) + 1, int(m.group(1))) if m.group(2) in MOIS else None
            continue
        if not jour:
            continue
        b = m.group(5)
        heure = re.search(r'font-bold text-black">\s*(\d{1,2})h(\d{2})', b)
        salle = re.search(r'font-light uppercase">\s*([A-Z]+)', b)
        cycle = re.search(r'<p class="font-title[^"]*">(.*?)</p>', b, re.S)
        note = re.search(r'<p class="border-brand[^"]*">(.*?)</p>', b, re.S)
        films = [texte(x) for x in re.findall(r'<p class="text-ink text-sm/\[1\.2\] font-semibold">(.*?)</p>', b, re.S)]
        films = [re.sub(r"\s+(CM|\d{1,2})$", "", re.sub(r"\s+CM\s+\d{1,2}$", "", f)) for f in films]
        textes = [texte(x) for x in re.findall(r'<span class="text-ink text-sm/\[1\.2\] font-semibold">(.*?)</span>', b, re.S)]
        yield {"id": m.group(4), "jour": jour, "heure": f"{int(heure.group(1)):02d}:{heure.group(2)}" if heure else None,
               "salle": salle.group(1) if salle else None, "cycle": texte(cycle.group(1)) if cycle else "",
               "note": texte(note.group(1)) if note else "", "films": films, "textes": textes}


def collect(debut, fin):
    res, vus = [], set()
    for m in _mois_a_lire(debut, fin):
        page = get(f"{BASE}/calendrier/{m.month:02d}-{m.year}")
        time.sleep(0.5)
        for s in _seances(page):
            if s["id"] in vus or not (debut <= s["jour"] <= fin):
                continue
            parole = " ".join([s["note"]] + s["textes"])
            if not PARLE.search(parole):
                continue
            vus.add(s["id"])
            url = f"{BASE}/seance/{s['id']}"
            salle, fin_h, img, resume = SALLES.get(s["salle"]), None, None, None
            try:
                p = get(url)
                og = re.search(r'og:title" content="[^"]*- ([^"]+)"', p)
                if og:
                    salle = html.unescape(og.group(1)).replace("Salle", "salle")
                # bloc « 18h00 / 20h35 / (153 min) » : l'heure juste avant la durée est la fin
                L = [x.strip() for x in html.unescape(re.sub(r"<[^>]+>", "\n", p)).split("\n") if x.strip()]
                k = next((i for i, x in enumerate(L) if re.fullmatch(r"\(\d+ min\)", x)), None)
                hf = re.fullmatch(r"(\d{1,2})h(\d{2})", L[k - 1]) if k else None
                fin_h = f"{int(hf.group(1)):02d}:{hf.group(2)}" if hf else None
                im = re.search(r'<img[^>]+src="(https://www\.cinematheque\.fr/storage/[^"]+)"', p)
                img = im.group(1) if im else None
            except RuntimeError:
                pass
            time.sleep(0.3)
            if s["films"]:
                titre = " / ".join(s["films"][:3])
                accroche = s["note"] or next((t for t in s["textes"] if PARLE.search(t)), "")
                if accroche:
                    titre += ", " + accroche[0].lower() + accroche[1:]
            else:
                titre = s["textes"][0] if s["textes"] else s["note"]
            if len(titre) > 160:
                titre = titre[:157].rsplit(" ", 1)[0] + "…"
            res.append(fiche(ville="paris", title=titre, day=s["jour"].isoformat(), start=s["heure"], end=fin_h,
                             lieu="Cinémathèque française" + (f", {salle}" if salle else ""), adresse=ADRESSE,
                             arrondissement="12e", url=url, img=img, credit=SOURCE,
                             theme="cinema", source=SOURCE,
                             resume=" · ".join(x for x in [s["cycle"]] + s["textes"] if x) or None))
    return res


if __name__ == "__main__":
    lancer(globals())
