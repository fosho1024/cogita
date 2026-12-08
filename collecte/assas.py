"""Université Paris-Panthéon-Assas : agenda public (HTML Drupal, `?page=N`), plus og:image de chaque événement.

La liste donne date, heures (« 19h - 21h », « Dès 18h30 »), type, lieu et parfois « Entrée libre ».
On écarte webinaires, ciné-clubs sans intervenant, journées portes ouvertes et le campus de Melun.
"""
import os
import re
import sys
import time
import datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, og_image, fiche, arr_paris, prix_txt, lancer  # noqa: E402

SOURCE = "Université Paris-Panthéon-Assas"
VILLES = ["paris"]
BASE = "https://www.assas-universite.fr"
MOIS = {"janv": 1, "févr": 2, "mars": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "août": 8, "sept": 9,
        "oct": 10, "nov": 11, "déc": 12}
EXCLURE = re.compile(r"webinaire|portes ouvertes|salon|forum|remise des diplômes|cérémonie|afterwork|soirée de gala|bien[- ]être", re.I)


def _h(s):
    m = re.match(r"(\d{1,2})h(\d\d)?", s or "")
    return f"{int(m.group(1)):02d}:{m.group(2) or '00'}" if m else None


def _events(page_html):
    for c in re.split(r'<div class="event d-flex', page_html)[1:]:
        a = re.search(r'<a href="(/fr/evenements/[^"]+)"[^>]*>(.*?)</a>', c, re.S)
        j = re.search(r'class="jour">(\d+)</p>\s*<p class="mois">([^<]+)</p>\s*<p class="annee">(\d{4})', c)
        if not (a and j):
            continue
        mois = MOIS.get(j.group(2).strip().lower().rstrip("."))
        if not mois:
            continue
        det = re.search(r'evenement__details[^>]*>(.*?)</div>', c, re.S)
        ps = [texte(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", det.group(1), re.S)] if det else []
        typ = re.search(r'type__evenement">(.*?)</p>', c, re.S)
        adr = re.search(r'class="adresse[^"]*">(.*?)</div>', c, re.S)
        adr = texte(re.sub(r"<br\s*/?>|</p>\s*<p>", ", ", adr.group(1))) if adr else ""
        heures = next((p for p in ps if re.search(r"\d{1,2}h", p)), "")
        hs = re.findall(r"\d{1,2}h\d{0,2}", heures)
        yield {"url": BASE + a.group(1), "titre": texte(a.group(2)), "jour": dt.date(int(j.group(3)), mois, int(j.group(1))),
               "start": _h(hs[0]) if hs else None, "end": _h(hs[1]) if len(hs) > 1 else None,
               "type": texte(typ.group(1)) if typ else "", "lieu": adr, "infos": " ".join(ps)}


def collect(debut, fin):
    res = []
    for page in range(0, 15):
        evs = list(_events(get(BASE + "/fr/evenements", {"page": page} if page else None)))
        if not evs:
            break
        for e in evs:
            if not (debut <= e["jour"] <= fin):
                continue
            if EXCLURE.search(e["titre"] + " " + e["type"]) or re.search(r"melun|\b77\d{3}\b", e["lieu"], re.I):
                continue
            if re.match(r"ciné-club", e["titre"], re.I) and not re.search(r"débat|présence|rencontre|discussion", e["titre"], re.I):
                continue
            img = None
            try:
                ph = get(e["url"])
                img = og_image(ph)
                if not img:  # pas d'og:image : visuel de l'événement (style « evenement_image »)
                    m_img = re.search(r'<img[^>]+src="(/sites/default/files/styles/evenement_image/[^"]+)"', ph)
                    img = BASE + m_img.group(1).replace("&amp;", "&") if m_img else None
                if img and re.search(r"logo|default_og|share", img, re.I):
                    img = None
            except Exception:
                pass
            time.sleep(0.5)
            cp = re.search(r"\b(75\d{3})\b", e["lieu"])
            m = re.search(r"\b(\d+(?:\s?bis)?,?\s+(?:rue|boulevard|bd|place|avenue|quai)\b[^,]+)", e["lieu"], re.I)
            lieu = re.sub(r",?\s*\d+(?:\s?bis)?,?\s+(?:rue|boulevard|bd|place|avenue|quai)\b.*", "", e["lieu"], flags=re.I) or e["lieu"]
            res.append(fiche(ville="paris", title=e["titre"], day=e["jour"].isoformat(), start=e["start"], end=e["end"],
                             lieu=lieu or "Université Paris-Panthéon-Assas", adresse=m.group(1) if m else None,
                             arrondissement=arr_paris(cp.group(1)) if cp else ("6e" if re.search(r"centre assas", e["lieu"], re.I) else None),
                             prix=prix_txt(txt=e["infos"]),
                             acces="Entrée libre" if re.search(r"entrée libre", e["infos"], re.I) else ("Sur inscription" if re.search(r"inscription", e["infos"], re.I) else None),
                             url=e["url"], img=img, credit=SOURCE, source=SOURCE, resume=e["type"] or None))
        if min(e["jour"] for e in evs) > fin:
            break
        time.sleep(0.5)
    return res


if __name__ == "__main__":
    lancer(globals())
