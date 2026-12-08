"""ENS-PSL : page agenda publique (HTML Drupal, `?page=N`), plus la page de chaque événement (adresse, visuel, tarif).

Les cycles et séminaires n'apparaissent qu'une fois dans la liste, à leur prochaine date. On écarte la vente de
livres, les concerts seuls et les visites (`EXCLURE`).
"""
import html as _html
import os
import re
import sys
import time
import datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import get, texte, fiche, arr_paris, prix_txt, lancer  # noqa: E402

SOURCE = "ENS-PSL"
VILLES = ["paris"]
BASE = "https://www.ens.psl.eu"
MOIS = {m: i + 1 for i, m in enumerate(
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
EXCLURE = re.compile(r"\bvente\b|visite|soutenance|portes ouvertes|concert(?!.*conf)|forum entreprises", re.I)


def _date_fr(s):
    m = re.search(r"(\d{1,2})\s+([a-zéû]+)\s+(\d{4})", s, re.I)
    if not m or m.group(2).lower() not in MOIS:
        return None
    return dt.date(int(m.group(3)), MOIS[m.group(2).lower()], int(m.group(1)))


def _elements(page_html):
    for a in re.findall(r'<a class="agenda_element[^"]*" href="([^"]+)">(.*?)</a>', page_html, re.S):
        href, c = a
        g = lambda cls: (lambda m: texte(m.group(2)) if m else "")(
            re.search(rf'<(div|h2) class="{cls}">(.*?)</\1>', c, re.S))
        yield {"url": BASE + href, "titre": g("title"), "sous": g("sous_title"), "cat": g("categorie"),
               "jour": _date_fr(g("date_start")), "heures": re.findall(r"<span>(\d\d)h(\d\d)</span>", c),
               "orga": g("organisateur")}


def _detail(url):
    t = get(url)
    adr = re.search(r'field--name-field-adresse-event[^>]*>(.*?)</div>', t, re.S)
    adr = texte(adr.group(1)) if adr else None
    img = None
    for src in re.findall(r'<img[^>]+src="(/sites/default/files/[^"]+)"', t):
        if not re.search(r"logo|/hr\.png", src, re.I):
            img = BASE + _html.unescape(src)
            break
    corps = re.search(r'field--name-field-corp[^>]*>(.*?)</div>', t, re.S)
    corps = texte(corps.group(1)) if corps else ""
    return adr, img, corps


def collect(debut, fin):
    res = []
    for page in range(0, 15):
        els = list(_elements(get(BASE + "/agenda", {"page": page} if page else None)))
        if not els:
            break
        for e in els:
            if not e["jour"] or not e["titre"]:
                continue
            if e["jour"] > fin:
                continue
            if e["jour"] < debut or EXCLURE.search(e["titre"] + " " + e["cat"]):
                continue
            adr = img = None
            corps = ""
            try:
                adr, img, corps = _detail(e["url"])
            except Exception:
                pass
            time.sleep(0.5)
            cp = re.search(r"\b(75\d{3})\b", adr or "")
            pa = re.search(r"Paris\s*(\d{1,2})(?:e|er|ème)?\b", adr or "")
            arr = arr_paris(cp.group(1)) if cp else (arr_paris(f"750{int(pa.group(1)):02d}") if pa else None)
            if adr and not cp and not pa and re.search(r"\b(9[1-5]\d{3}|7[78]\d{3})\b", adr):
                continue  # hors Paris (Montrouge, Jourdan est à Paris 14e)
            if re.search(r"\ben ligne\b|visioconf", (adr or ""), re.I):
                continue
            h = e["heures"]
            resume = " · ".join(x for x in (e["sous"], e["orga"]) if x) or None
            res.append(fiche(ville="paris", title=e["titre"], day=e["jour"].isoformat(),
                             start=f"{h[0][0]}:{h[0][1]}" if h else None,
                             end=f"{h[1][0]}:{h[1][1]}" if len(h) > 1 else None,
                             lieu="École normale supérieure" if not adr or re.search(r"ulm|jourdan|lhomond|rataud|ENS", adr, re.I) else None, adresse=re.sub(r",?\s*(75\d{3}|Paris\s*\d).*", "", adr or "") or None,
                             arrondissement=arr,
                             prix=prix_txt(txt=corps), acces="Sur inscription" if re.search(r"inscri", corps, re.I) else None,
                             url=e["url"], img=img, credit=SOURCE, source=SOURCE, resume=resume))
        if all(e["jour"] and e["jour"] > fin for e in els):
            break
        time.sleep(0.5)
    return res


if __name__ == "__main__":
    lancer(globals())
