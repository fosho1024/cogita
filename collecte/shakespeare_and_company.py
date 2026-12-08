"""Shakespeare and Company (librairie, Paris 5e) : page publique /events (HTML), partie « à venir » avant
« Past Events ». Rencontres d'auteurs en anglais, gratuites. Les simples séances de dédicace (« SIGNING ») sont écartées.
"""
import datetime as _dt
import html as _html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, prix_txt, lancer  # noqa: E402

SOURCE = "Shakespeare and Company"
VILLES = ["paris"]
BASE = "https://www.shakespeareandcompany.com"
MOIS = {m: i + 1 for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                         "september", "october", "november", "december"))}


def collect(debut, fin):
    h = get(BASE + "/events")
    h = h.split("Past Events")[0]
    h = h[h.find('<main'):]
    res = []
    # Chaque événement : un titre en lien vers /events/<slug>, puis la date « 10 December 2026 » et l'heure.
    for m in re.finditer(r'<h[23][^>]*>\s*<a[^>]+href="(https://www\.shakespeareandcompany\.com/events/[^"]+)"[^>]*>(.*?)</a>', h, re.S):
        url, titre = m.group(1), texte(m.group(2))
        suite = h[m.end():m.end() + 3000]
        avant = h[max(0, m.start() - 3000):m.start()]
        d = re.search(r"(\d{1,2})\s+(" + "|".join(MOIS) + r")\s+(\d{4})", texte(suite), re.I)
        if not d or re.match(r"signing", titre, re.I):
            continue
        jour = _dt.date(int(d.group(3)), MOIS[d.group(2).lower()], int(d.group(1)))
        if not (debut <= jour <= fin):
            continue
        hh = re.search(r"\b(\d{1,2}):(\d{2})\b", texte(suite)[d.end() - d.start():][:80])
        corps = re.search(r'class="mt-6 c--copy">(.*?)</div>', suite, re.S)
        corps = texte(corps.group(1)) if corps else ""
        imgs = re.findall(r'<img[^>]+alt="([^"]*)"[^>]+data-src="([^"]+)"', avant)
        img, credit = (imgs[-1][1], imgs[-1][0]) if imgs else (None, None)
        cr = re.search(r"photo\s*credit\s*(.+)", _html.unescape(credit or ""), re.I)
        res.append(fiche(ville="paris", title=titre, day=jour.isoformat(),
                         start=f"{int(hh.group(1)):02d}:{hh.group(2)}" if hh else None, end=None,
                         lieu="Shakespeare and Company" + (", café" if "café" in titre.lower() else ""),
                         adresse="37 rue de la Bûcherie", arrondissement="5e",
                         prix=prix_txt(txt=corps), acces="Entrée libre" if re.search(r"open to all", corps, re.I) else None,
                         url=url, img=img, credit=cr.group(1).strip() if cr else SOURCE, theme="litterature",
                         source=SOURCE, resume=corps.split("Free &")[0].strip() or None))
    return res


if __name__ == "__main__":
    lancer(globals())
