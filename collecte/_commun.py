"""Outils communs aux collecteurs Cogita! (bibliothèque standard Python seulement, pas d'IA).

Chaque collecteur est un fichier `collecte/<nom>.py` qui expose :
    SOURCE = "Nom lisible de la source"
    VILLES = ["paris"]            # paris, lyon, marseille
    def collect(debut: date, fin: date) -> list[dict]   # liste de fiches faites avec fiche(...)
et se lance seul :  python3 collecte/<nom>.py   → écrit donnees/brut/<nom>.json

Une fiche (format commun) :
    ville      "paris" | "lyon" | "marseille"
    title      titre tel que publié (sans HTML)
    day        "AAAA-MM-JJ" (heure de Paris)
    start/end  "HH:MM" ou None
    lieu       nom du lieu ; adresse : rue + n° ; arrondissement : "11e", "1er" (ou None)
    prix       "Gratuit" | "12 €" | "5 à 10 €" | None si inconnu
    acces      "Sur inscription" | "Entrée libre" | "Complet" | None
    url        page de l'événement (obligatoire, sert à dédoublonner)
    img        URL d'une image (og:image ou visuel de la source) ou None
    credit     crédit de l'image si la source le donne, sinon le nom de la source
    theme      None (le classement par mots-clés est fait après) ou un des 9 sujets si la source le dit clairement
    source     nom lisible de la source
    resume     1 à 2 phrases de la source (texte brut, 300 caractères max) ou None
"""
import datetime as _dt
import html as _html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUT = os.path.join(RACINE, "donnees", "brut")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
SUJETS = ("art", "cinema", "litterature", "musique", "histoire", "philo", "sciences", "societe", "tech")
CHAMPS = ("ville", "title", "day", "start", "end", "lieu", "adresse", "arrondissement", "prix", "acces",
          "url", "img", "credit", "theme", "source", "resume")


def fenetre(jours=30):
    """(debut, fin) : aujourd'hui à Paris → +jours."""
    d = _dt.datetime.now(PARIS).date()
    return d, d + _dt.timedelta(days=jours)


def get(url, params=None, headers=None, timeout=25, essais=3, binaire=False):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params, doseq=True)
    h = {"User-Agent": UA, "Accept-Language": "fr-FR,fr;q=0.9"}
    h.update(headers or {})
    err = None
    for i in range(essais):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                b = r.read()
                return b if binaire else b.decode(r.headers.get_content_charset() or "utf-8", "replace")
        except urllib.error.HTTPError as e:
            err = e
            if e.code in (403, 404, 410, 451):
                break
        except Exception as e:  # réseau, timeout
            err = e
        time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"GET {url} : {err}")


def get_json(url, params=None, headers=None, **kw):
    return json.loads(get(url, params, headers, **kw))


def texte(s):
    """HTML → texte brut sur une ligne."""
    if not s:
        return ""
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>|</p>", " ", s, flags=re.I)
    s = _html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s).strip()


def og_image(page_html):
    m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', page_html) or \
        re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', page_html)
    return _html.unescape(m.group(1)) if m else None


def en_paris(x):
    """datetime aware/naive ou chaîne ISO → datetime à l'heure de Paris."""
    if isinstance(x, str):
        x = _dt.datetime.fromisoformat(x.replace("Z", "+00:00"))
    if x.tzinfo is None:
        return x.replace(tzinfo=PARIS)
    return x.astimezone(PARIS)


def prix_txt(gratuit=None, txt=None):
    if gratuit is True:
        return "Gratuit"
    t = texte(txt or "")
    if re.search(r"\bgratuit|entr[ée]e libre|free\b", t, re.I):
        return "Gratuit"
    m = re.findall(r"(\d+(?:[.,]\d{1,2})?)\s*(?:€|euros?)", t)
    if m:
        v = sorted({float(x.replace(",", ".")) for x in m})
        f = lambda n: (str(int(n)) if n == int(n) else str(n).replace(".", ",")) + " €"
        return f(v[0]) if len(v) == 1 else f"{f(v[0])[:-2]} à {f(v[-1])}"
    return None


def arr_paris(cp):
    """'75011' → '11e', '75001' → '1er'."""
    m = re.match(r"750(\d\d)", str(cp or ""))
    if not m:
        return None
    n = int(m.group(1))
    return "1er" if n == 1 else f"{n}e"


def fiche(**kw):
    f = {k: kw.get(k) for k in CHAMPS}
    for k in ("title", "lieu", "adresse", "resume", "credit"):
        if f[k]:
            f[k] = texte(f[k])
    if f["resume"] and len(f["resume"]) > 300:
        f["resume"] = f["resume"][:297].rsplit(" ", 1)[0] + "…"
    if f["theme"] not in SUJETS:
        f["theme"] = None
    for k in ("start", "end"):
        if f[k]:
            f[k] = f[k][:5]
    if f["start"] == "00:00" and f["end"] in (None, "00:00", "23:59"):
        f["start"] = f["end"] = None
    return f


# --- iCal ------------------------------------------------------------------------------------
def _ics_dt(val, params):
    val = val.strip()
    if re.fullmatch(r"\d{8}", val):
        return _dt.datetime.strptime(val, "%Y%m%d").replace(tzinfo=PARIS), True
    tz = PARIS
    m = re.search(r"TZID=([^;:]+)", params)
    if val.endswith("Z"):
        tz = _dt.timezone.utc
        val = val[:-1]
    elif m:
        try:
            tz = ZoneInfo(m.group(1).strip('"'))
        except Exception:
            tz = PARIS
    d = _dt.datetime.strptime(val[:15], "%Y%m%dT%H%M%S")
    return d.replace(tzinfo=tz).astimezone(PARIS), False


def ics(text):
    """Texte iCal → liste de dicts {summary, start, end, allday, location, url, description, uid}."""
    text = re.sub(r"\r?\n[ \t]", "", text)  # dépliage des lignes
    out = []
    for bloc in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, re.S):
        ev = {}
        for ligne in bloc.strip().splitlines():
            if ":" not in ligne:
                continue
            k, v = ligne.split(":", 1)
            nom, _, params = k.partition(";")
            nom = nom.upper()
            v2 = v.replace("\\n", " ").replace("\\,", ",").replace("\\;", ";").strip()
            if nom in ("DTSTART", "DTEND"):
                try:
                    ev[nom.lower()[2:]], ev["allday"] = _ics_dt(v, params)
                except Exception:
                    pass
            elif nom in ("SUMMARY", "LOCATION", "URL", "DESCRIPTION", "UID"):
                ev[nom.lower()] = v2
        if "start" in ev and ev.get("summary"):
            out.append(ev)
    return out


def ics_fiches(text, ville, source, debut, fin, lieu=None, adresse=None, arrondissement=None, prix=None, garder=None):
    """Raccourci : flux iCal → fiches dans la fenêtre. garder(ev) -> bool pour filtrer."""
    res = []
    for ev in ics(text):
        s = ev["start"]
        if not (debut <= s.date() <= fin) or (garder and not garder(ev)):
            continue
        e = ev.get("end")
        url = ev.get("url") or (re.search(r"https?://\S+", ev.get("description", "")) or [None])[0]
        res.append(fiche(ville=ville, title=ev["summary"], day=s.date().isoformat(),
                         start=None if ev.get("allday") else s.strftime("%H:%M"),
                         end=e.strftime("%H:%M") if e and not ev.get("allday") else None,
                         lieu=lieu or ev.get("location"), adresse=adresse, arrondissement=arrondissement,
                         prix=prix or prix_txt(txt=ev.get("description")), url=url, source=source,
                         resume=ev.get("description")))
    return res


# --- Lancement -------------------------------------------------------------------------------
def sauver(nom, fiches):
    os.makedirs(BRUT, exist_ok=True)
    vues, propres = set(), []
    for f in fiches:
        if not (f.get("title") and f.get("day") and f.get("url")):
            continue
        k = (f["day"], f["url"], f["title"].lower())
        if k in vues:
            continue
        vues.add(k)
        propres.append(f)
    propres.sort(key=lambda f: (f["day"], f["start"] or "", f["title"]))
    with open(os.path.join(BRUT, nom + ".json"), "w") as fh:
        json.dump({"source": nom, "lu_le": _dt.datetime.now(PARIS).isoformat(timespec="seconds"),
                   "n": len(propres), "fiches": propres}, fh, ensure_ascii=False, indent=1)
    return propres


def lancer(module_globals, jours=30):
    """À appeler dans `if __name__ == "__main__": lancer(globals())`."""
    nom = os.path.splitext(os.path.basename(module_globals["__file__"]))[0]
    debut, fin = fenetre(jours)
    t = time.time()
    fiches = module_globals["collect"](debut, fin)
    propres = sauver(nom, fiches)
    par_jour = {}
    for f in propres:
        par_jour[f["day"]] = par_jour.get(f["day"], 0) + 1
    print(f"{nom}: {len(propres)} fiches ({debut} → {fin}) en {time.time() - t:.0f}s ; "
          f"{sum(1 for f in propres if f['img'])} avec image ; par jour : {par_jour}")
    if not propres:
        sys.exit(2)  # zéro = alerte
