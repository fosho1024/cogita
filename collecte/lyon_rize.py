"""Le Rize (Villeurbanne) : flux iCal public du site (WordPress Events Manager) https://lerize.villeurbanne.fr/events.ics.

Distinct de l'agenda OpenAgenda de Villeurbanne (uid 49283376, fait par le collecteur OpenAgenda) : le flux du site
porte les catégories et le visuel (ATTACH). On garde les catégories Conférence, Débats, Rencontre, ECHANGES,
hors jeune public, ateliers et clubs (lecture, ados).
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, fiche, lancer, prix_txt, _ics_dt  # noqa: E402

SOURCE = "Le Rize (Villeurbanne)"
VILLES = ["lyon"]
FLUX = "https://lerize.villeurbanne.fr/events.ics"
CAT_OK = re.compile(r"Conf[ée]rence|D[ée]bats?|Rencontre|ECHANGES", re.I)
CAT_NON = re.compile(r"Jeune public|Atelier|Sp[ée]cial familles", re.I)
TITRE_NON = re.compile(r"\bclub\b|rejoignez|bouquins|histoires\s*!", re.I)


def _champ(bloc, nom):
    m = re.search(r"^" + nom + r"((?:;[^:\n]*)?):(.*)$", bloc, re.M)
    if not m:
        return "", ""
    v = m.group(2).replace("\\n", " ").replace("\\,", ",").replace("\\;", ";").strip()
    return v, m.group(1)


def collect(debut, fin):
    t = re.sub(r"\r?\n[ \t]", "", get(FLUX))
    res = []
    for b in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", t, re.S):
        titre, _ = _champ(b, "SUMMARY")
        cats, _ = _champ(b, "CATEGORIES")
        if not titre or not CAT_OK.search(cats) or CAT_NON.search(cats) or TITRE_NON.search(titre):
            continue
        v, p = _champ(b, "DTSTART")
        try:
            s, allday = _ics_dt(v, p)
        except Exception:
            continue
        if not (debut <= s.date() <= fin):
            continue
        v, p = _champ(b, "DTEND")
        try:
            e, _ = _ics_dt(v, p) if v else (None, None)
        except Exception:
            e = None
        desc, _ = _champ(b, "DESCRIPTION")
        loc, _ = _champ(b, "LOCATION")
        img, _ = _champ(b, "ATTACH")
        url, _ = _champ(b, "URL")
        res.append(fiche(ville="lyon", title=titre, day=s.date().isoformat(),
                         start=None if allday else s.strftime("%H:%M"),
                         end=e.strftime("%H:%M") if e and not allday else None,
                         lieu=loc or "Le Rize", adresse=None if loc else "23-25 rue Valentin-Haüy, 69100 Villeurbanne",
                         arrondissement=None, prix=prix_txt(txt=desc), acces=None, url=url,
                         img=img or None, credit="Le Rize" if img else None, theme=None, source=SOURCE, resume=desc))
    return res


if __name__ == "__main__":
    lancer(globals())
