"""Assemble les fiches brutes des collecteurs en données du site.

Entrée : donnees/brut/*.json (un fichier par collecteur, format collecte/_commun.py).
Sortie : donnees/site.json (villes au format du template), donnees/geo.json (carte),
         donnees/img/<id>.jpg (images 720 px), donnees/alertes.json (sources à zéro).
Étapes : fenêtre de 31 jours, exclusions, dédoublonnage jour + titre, sujet par mots-clés,
         géocodage api-adresse.data.gouv.fr avec cache, images redimensionnées (sips ou Pillow).
Usage : python3 traitement/assembler.py [--sans-images]
Bibliothèque standard seulement (sips sur Mac ; Pillow si présent, sinon image d'origine).
"""
import glob, hashlib, json, math, os, re, shutil, subprocess, sys, time, unicodedata
import urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = f"{R}/donnees"
IMG = f"{D}/img"
UA = "Mozilla/5.0 (compatible; CogitaBot/1.0; +https://joincogita.com/a-propos)"
VILLES = {"paris": ("Paris", "75"), "lyon": ("Lyon", "69"), "marseille": ("Marseille", "13")}
NDAYS = 31

# Événements tagués « conférence » par les sources mais qui n'en sont pas (vérifiés le 08/12/2026).
EXCLUS = re.compile(r"radeau de la m[ée]duse|planet parade|hall en sc[eè]ne|sortie de r[ée]sidence|"
                    r"\bvisite guid[ée]e\b|\batelier (?:cr[ée]atif|enfants?)\b|\bbrunch\b|d[ée]dicace", re.I)
# Sujet par mots-clés, du plus précis au plus large ; « societe » par défaut.
SUJETS = [
    ("cinema", r"cin[ée]|\bfilms?\b|projection|documentaire|court[- ]m[ée]trage|r[ée]alisat(?:eur|rice)"),
    ("tech", r"\bIA\b|intelligence artificielle|num[ée]rique|\bdata\b|algorithm|robot|cyber|\btech|\bcode\b|startup|\bweb\b|informatique"),
    ("musique", r"musique|musical|concert|\bjazz\b|op[ée]ra|piano|compositeur|chanson|orchestre"),
    ("litterature", r"litt[ée]ra|\blivres?\b|lecture|po[ée]sie|po[eè]te|roman|[ée]crivain|autrice|\bBD\b|bande dessin[ée]e|[ée]dition"),
    ("philo", r"philosoph|[ée]thique|m[ée]taphysique|spinoza|\bkant\b|nietzsche|\bpens[ée]e\b"),
    ("histoire", r"histoire|historien|arch[ée]olog|antiqu|m[ée]di[ée]v|\bguerre|r[ée]volution|patrimoine|archives|\bmus[ée]e d'histoire"),
    ("sciences", r"science|physique|biolog|chimie|astro|climat|cerveau|neuro|math[ée]mat|[ée]colog|g[ée]n[ée]ti|sant[ée]|m[ée]decin|[ée]nergie|cellul|plan[eè]te|vivant|oc[ée]an"),
    ("art", r"\barts?\b|exposition|peint|photograph|architect|\bdesign|sculpt|danse|th[ée][aâ]tre|\bmus[ée]e"),
]
SUJETS = [(k, re.compile(p, re.I)) for k, p in SUJETS]


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s)[:40]


def aujourdhui():
    # Europe/Paris sans zoneinfo : UTC+1 l'hiver, UTC+2 de fin mars à fin octobre (approximation suffisante pour une date).
    n = datetime.now(timezone.utc)
    return (n + timedelta(hours=2 if 4 <= n.month <= 10 else 1)).date()


def sujet(f):
    if f.get("theme"):
        return {"arts": "art"}.get(f["theme"], f["theme"])
    txt = f"{f.get('title') or ''} {f.get('resume') or ''}"
    for k, rx in SUJETS:
        if rx.search(txt):
            return k
    return "societe"


def lire_brut():
    """Lit donnees/brut/. Une source à zéro ou cassée reprend sa dernière collecte réussie
    (donnees/brut-prev/, gardée 7 jours) pour qu'une panne d'un soir ne vide pas le site."""
    fiches, sources, alertes = [], {}, []
    off_p = f"{R}/traitement/sources-off.txt"  # sources coupées (ex. robots.txt qui refuse les robots d'IA)
    off = {l.strip() for l in open(off_p)} if os.path.exists(off_p) else set()
    noms = {os.path.basename(p)[:-5] for p in glob.glob(f"{D}/brut/*.json") + glob.glob(f"{D}/brut-prev/*.json")}

    def charger(p):
        try:
            return json.load(open(p))
        except Exception:
            return None

    for nom in sorted(noms - off):
        j = charger(f"{D}/brut/{nom}.json")
        if not (j and j.get("fiches")):
            alertes.append({"source": nom, "n": 0, "lu_le": (j or {}).get("lu_le")})
            prev = charger(f"{D}/brut-prev/{nom}.json")
            lu = (prev or {}).get("lu_le") or ""
            if prev and prev.get("fiches") and lu[:10] >= (date.today() - timedelta(days=7)).isoformat():
                alertes[-1]["repli"] = lu
                j = prev
        if j and j.get("fiches"):
            os.makedirs(f"{D}/brut-ok", exist_ok=True)
            json.dump(j, open(f"{D}/brut-ok/{nom}.json", "w"), ensure_ascii=False)
        for f in (j or {}).get("fiches", []):
            f["_fichier"] = nom
            fiches.append(f)
            if f.get("ville") and f.get("source"):
                sources.setdefault(f["ville"], set()).add(f["source"])
    return fiches, sources, alertes


def score(f):
    # Garder la meilleure fiche d'un doublon : avec image, heure, adresse, résumé.
    return (bool(f.get("img")), bool(f.get("start")), bool(f.get("adresse")), len(f.get("resume") or ""))


def manuels():
    """Retraits (dates fausses dans une source) et corrections d'heure de collecte/ajouts_manuels.json."""
    p = f"{R}/collecte/ajouts_manuels.json"
    j = json.load(open(p)) if os.path.exists(p) else {}
    retraits = {(r["url"], d) for r in j.get("retraits", []) for d in r["days"]}
    return retraits, j.get("corrections", [])


def choisir(fiches, debut, fin):
    garde = {}
    retraits, corrections = manuels()
    for f in fiches:
        if (f.get("url"), f.get("day")) in retraits:
            continue
        for c in corrections:
            if c["day"] == f.get("day") and c["titre_contient"] in (f.get("title") or ""):
                f["start"] = c.get("start", f.get("start"))
                f["end"] = c.get("end", f.get("end") if "start" not in c else None)
                if c.get("prix"):
                    f["prix"] = c["prix"]
                if c.get("lieu"):
                    f["lieu"] = c["lieu"]
        if f.get("ville") not in VILLES or not f.get("title") or not f.get("day"):
            continue
        if not (debut <= f["day"] <= fin):
            continue
        if f.get("_fichier") != "ajouts_manuels" and EXCLUS.search(f["title"]):  # un ajout manuel est déjà vérifié
            continue
        k = (f["ville"], f["day"], norm(f["title"]))
        if k not in garde or score(f) > score(garde[k]):
            garde[k] = f
    return list(garde.values())


# ---------- carte ----------
def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def carte(ville):
    """Contours des arrondissements et projection, en cache dans donnees/carte-<ville>.json."""
    p = f"{D}/carte-{ville}.json"
    if os.path.exists(p):
        return json.load(open(p))
    nom, dep = VILLES[ville]
    fc = _get(f"https://geo.api.gouv.fr/communes?codeDepartement={dep}&type=arrondissement-municipal&format=geojson&geometry=contour&fields=nom,code")
    feats = [f for f in fc["features"] if nom in f["properties"]["nom"]]
    rings_of = lambda g: g["coordinates"] if g["type"] == "Polygon" else [r for poly in g["coordinates"] for r in poly]
    pts = [pt for f in feats for ring in rings_of(f["geometry"]) for pt in ring]
    lon0 = sum(q[0] for q in pts) / len(pts); lat0 = sum(q[1] for q in pts) / len(pts); k = math.cos(math.radians(lat0))
    xs = [(q[0] - lon0) * k for q in pts]; ys = [-(q[1] - lat0) for q in pts]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    sc = 1000 / (maxx - minx)
    c = {"lon0": lon0, "lat0": lat0, "k": k, "minx": minx, "miny": miny, "sc": sc, "w": 1000, "h": round((maxy - miny) * sc), "paths": [], "cent": {}}
    for f in feats:
        rings = rings_of(f["geometry"]); d = ""
        for ring in rings:
            last = None; seg = []
            for lon, lat in ring:
                x, y = proj(c, lon, lat)
                if last and abs(x - last[0]) + abs(y - last[1]) < 4:
                    continue
                seg.append(f"{x},{y}"); last = (x, y)
            if len(seg) > 2:
                d += "M" + "L".join(seg) + "Z"
        c["paths"].append(d)
        m = re.search(r"(\d+)", f["properties"]["nom"])
        ring = rings[0]
        c["cent"][str(int(m.group(1)) if m else 0)] = proj(c, sum(q[0] for q in ring) / len(ring), sum(q[1] for q in ring) / len(ring))
    json.dump(c, open(p, "w"))
    return c


def proj(c, lon, lat):
    return (round(((lon - c["lon0"]) * c["k"] - c["minx"]) * c["sc"], 1), round((-(lat - c["lat0"]) - c["miny"]) * c["sc"], 1))


class Geocache:
    def __init__(self):
        self.p = f"{D}/geocache.json"
        self.c = json.load(open(self.p)) if os.path.exists(self.p) else {}

    def __call__(self, q, ville):
        if q in self.c:
            return self.c[q]
        try:
            j = _get("https://api-adresse.data.gouv.fr/search/?" + urllib.parse.urlencode({"q": q, "limit": 1}))
            f = (j.get("features") or [None])[0]
            ok = f and VILLES[ville][0].lower() in (f["properties"].get("city", "") + f["properties"].get("label", "")).lower() and f["properties"]["score"] > 0.35
            self.c[q] = f["geometry"]["coordinates"] if ok else None
        except Exception:
            return None  # pas mis en cache : on réessaiera la nuit suivante
        time.sleep(0.05)
        return self.c[q]

    def sauver(self):
        json.dump(self.c, open(self.p, "w"), ensure_ascii=False)


def placer(e, c, geo, ville):
    nom = VILLES[ville][0]
    for q in [f"{e['rue']} {nom}" if e["rue"] else None, f"{e['lieu']} {nom}" if e["lieu"] else None]:
        if q:
            ll = geo(q, ville)
            if ll:
                xy = proj(c, *ll)
                if 0 <= xy[0] <= 1000 and -20 <= xy[1] <= c["h"] + 20:
                    return xy
    m = re.search(r"(\d+)", e.get("arr") or "")
    n = str(int(m.group(1))) if m else None
    if n in c["cent"]:
        h = sum(map(ord, e["id"]))
        x, y = c["cent"][n]
        return (round(x + (h % 17 - 8) * 2.5, 1), round(y + (h % 13 - 6) * 2.5, 1))
    return None


# ---------- images ----------
def image(eid, url):
    out = f"{IMG}/{eid}.jpg"
    if os.path.exists(out) and os.path.getsize(out) > 3000:
        return True
    src = f"{IMG}/.src-{eid}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r, open(src, "wb") as w:
            w.write(r.read(8_000_000))
        if shutil.which("sips"):
            subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "70", "--resampleWidth", "720", src, "--out", out], capture_output=True, timeout=60)
        else:
            try:
                from PIL import Image
                im = Image.open(src).convert("RGB"); im.thumbnail((720, 2000)); im.save(out, "JPEG", quality=70, optimize=True)
            except Exception:
                pass
    except Exception:
        pass
    finally:
        if os.path.exists(src):
            os.remove(src)
    return os.path.exists(out) and os.path.getsize(out) > 3000


def tops(evs, debut, jours):
    fin = (date.fromisoformat(debut) + timedelta(days=jours)).isoformat()
    cand = [e for e in evs if e["img"] and not e["complet"] and debut <= e["day"] < fin]
    cand.sort(key=lambda e: (e["prix"] != "Gratuit", e["day"], e["s"] or "99"))
    out, vus = [], set()
    for e in cand:  # un sujet différent par place tant que possible
        if e["th"] not in vus:
            out.append(e["id"]); vus.add(e["th"])
        if len(out) == 5:
            return out
    return (out + [e["id"] for e in cand if e["id"] not in out])[:5]


def main():
    sans_images = "--sans-images" in sys.argv
    os.makedirs(IMG, exist_ok=True)
    jour = aujourdhui(); debut = jour.isoformat(); fin = (jour + timedelta(days=NDAYS - 1)).isoformat()
    fiches, sources, alertes = lire_brut()
    retenues = choisir(fiches, debut, fin)
    geo = Geocache()
    cities, geojs = {}, {}
    for ville, (nom, _) in VILLES.items():
        evs = []
        for f in sorted((f for f in retenues if f["ville"] == ville), key=lambda f: (f["day"], f.get("start") or "99", f["title"])):
            eid = hashlib.sha1(f"{ville}|{f['day']}|{norm(f['title'])}".encode()).hexdigest()[:8]
            titre = f["title"].replace("œ", "oe").replace("Œ", "Oe")
            acc = f.get("acces") or ""
            evs.append(dict(id=eid, t=titre, th=sujet(f), day=f["day"], s=f.get("start") or "", e=f.get("end") or "",
                            lieu=f.get("lieu") or "", rue=f.get("adresse") or "", cp="", arr=f.get("arrondissement") or "",
                            prix=f.get("prix"), acc=acc or None, complet=bool(re.search(r"\bcomplet\b", acc + " " + titre, re.I)),
                            url=f.get("url"), resa=None, lead=(f.get("resume") or "")[:180], org=f.get("source"),
                            img_src=f.get("img"), credit=f.get("credit") or f.get("source")))
        if not sans_images:
            with ThreadPoolExecutor(8) as ex:
                oks = list(ex.map(lambda e: bool(e["img_src"]) and image(e["id"], e["img_src"]), evs))
        else:
            oks = [os.path.exists(f"{IMG}/{e['id']}.jpg") for e in evs]
        for e, ok in zip(evs, oks):
            e["img"] = ok; e.pop("img_src")
        c = carte(ville)
        pts = {}
        for e in evs:
            xy = placer(e, c, geo, ville)
            if xy:
                pts[e["id"]] = xy
        geojs[ville] = {"w": c["w"], "h": c["h"], "paths": c["paths"], "pts": pts}
        lu = date.today().strftime("%d/%m/%Y")
        cities[ville] = dict(label=nom, events=evs, topWeek=tops(evs, debut, 7), topMonth=tops(evs, debut, NDAYS),
                             source="Sources : " + ", ".join(sorted(sources.get(ville, []))) + f", lues le {lu}.")
        print(f"{ville}: {len(evs)} confs, {sum(e['img'] for e in evs)} avec image, {len(pts)} placées sur la carte")
    geo.sauver()
    json.dump(cities, open(f"{D}/site.json", "w"), ensure_ascii=False)
    json.dump(geojs, open(f"{D}/geo.json", "w"))
    json.dump({"le": datetime.now().isoformat(timespec="minutes"), "alertes": alertes}, open(f"{D}/alertes.json", "w"), ensure_ascii=False, indent=1)
    print(f"fenêtre {debut} → {fin} · {len(fiches)} fiches lues · {len(retenues)} gardées · {len(alertes)} alerte(s)")
    for a in alertes:
        print("ALERTE", a)


if __name__ == "__main__":
    main()
