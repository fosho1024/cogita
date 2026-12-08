"""TNP, Théâtre National Populaire (Villeurbanne) : agenda public (HTML, WordPress, une seule page)
https://www.tnp-villeurbanne.com/agenda/ (le robots.txt interdit /wp-json/ : on ne l'utilise pas).

Le TNP programme surtout des spectacles (écartés). On garde :
- les représentations marquées du picto « Rencontre » (rencontre avec l'équipe artistique après le spectacle) ;
- les rendez-vous dont le titre dit conférence, rencontre, table ronde, débat, café, lecture.
Visuel et crédit : og:image de la page du spectacle (une requête par spectacle).
"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, lancer, og_image  # noqa: E402

SOURCE = "TNP Villeurbanne"
VILLES = ["lyon"]
AGENDA = "https://www.tnp-villeurbanne.com/agenda/"
TITRE_OK = re.compile(r"conf[ée]rence|rencontre|table[- ]ronde|d[ée]bat|caf[ée] |lecture|journ[ée]e mortelle|causerie", re.I)
SALLES = "8 place Lazare-Goujon, 69100 Villeurbanne"


def collect(debut, fin):
    h = get(AGENDA)
    jours = re.split(r'id="agenda-day-(\d{8})"', h)
    retenus = []
    for k in range(1, len(jours), 2):
        d = jours[k]
        jour = f"{d[:4]}-{d[4:6]}-{d[6:]}"
        if not (debut.isoformat() <= jour <= fin.isoformat()):
            continue
        for item in re.findall(r'class="agenda-manifestation-item (.*?)(?=class="agenda-manifestation-item |\Z)', jours[k + 1], re.S):
            m = re.search(r'href="([^"]+)" class="agenda-manifestation-item__title">(.*?)</a>', item, re.S)
            if not m:
                continue
            url, titre = m.group(1), texte(m.group(2))
            rencontre = "picto-rencontre" in item
            if not (rencontre or TITRE_OK.search(titre)):
                continue
            tm = re.search(r'<time class="agenda-manifestation-item__time" datetime="(\d{1,2}):(\d{2})"', item)
            salle = texte((re.search(r'manifestation-place">(.*?)</p>', item, re.S) or [None, ""])[1])
            retenus.append((jour, f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else None, url, titre, rencontre, salle))

    pages = {}
    res = []
    for jour, start, url, titre, rencontre, salle in retenus:
        if url not in pages:
            time.sleep(1)
            try:
                p = get(url)
                cred = re.search(r"©\s*([A-ZÉ][\w\-’' .]{2,40}?)(?:\s*<|\s*$|,)", p)
                desc = re.search(r'<meta property="og:description" content="([^"]+)"', p)
                pages[url] = (og_image(p), cred.group(1).strip() if cred else None, desc.group(1) if desc else None)
            except Exception as e:
                print("  page illisible", url, e, file=sys.stderr)
                pages[url] = (None, None, None)
        img, cred, desc = pages[url]
        if rencontre:
            titre = f"{titre} + rencontre avec l'équipe artistique"
            desc = "Rencontre avec l'équipe artistique après la représentation. " + (desc or "")
        res.append(fiche(ville="lyon", title=titre, day=jour, start=start, end=None,
                         lieu=f"TNP, {salle}" if salle else "TNP", adresse=SALLES, arrondissement=None,
                         prix=None, acces=None, url=url, img=img, credit=(cred or SOURCE) if img else None,
                         theme=None, source=SOURCE, resume=desc))
    return res


if __name__ == "__main__":
    lancer(globals())
