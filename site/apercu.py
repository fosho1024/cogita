"""Aperçu rapide : template + données au format maquette (villes) + carte → dist-apercu/index.html.
Usage : python3 site/apercu.py [donnees.json] [geo.json]
"""
import json, os, shutil, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data = sys.argv[1] if len(sys.argv) > 1 else f"{R}/maquette/donnees/donnees-v6.json"
geo = sys.argv[2] if len(sys.argv) > 2 else f"{R}/maquette/donnees/geo.json"
out = os.environ.get("OUT") or f"{R}/site/dist-apercu"
os.makedirs(out + "/img", exist_ok=True)
cities = json.load(open(data))
ld = []
for c in cities.values():
    for e in c["events"]:
        ld.append({"@context": "https://schema.org", "@type": "Event", "name": e["t"],
                   "startDate": f"{e['day']}T{e['s'] or '00:00'}:00+01:00",
                   "location": {"@type": "Place", "name": e["lieu"], "address": {"@type": "PostalAddress", "streetAddress": e.get("rue") or "", "addressLocality": c["label"], "addressCountry": "FR"}},
                   "isAccessibleForFree": e.get("prix") == "Gratuit", "url": e.get("url")})
t = open(f"{R}/site/template.html").read()
t = t.replace("__GEO__", open(geo).read()).replace("__CITIES__", json.dumps(cities, ensure_ascii=False)).replace("__LD__", json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"))
open(out + "/index.html", "w").write(t)
src_img = sys.argv[3] if len(sys.argv) > 3 else f"{R}/maquette/img"
for f in os.listdir(src_img):
    if not os.path.exists(f"{out}/img/{f}"):
        shutil.copy(f"{src_img}/{f}", f"{out}/img/{f}")
shutil.copy(f"{R}/maquette/logos/5-poster-sans-slogan.png", f"{out}/img/logo.jpg") if not os.path.exists(f"{out}/img/logo.jpg") else None
print("ok", out, sum(len(c["events"]) for c in cities.values()), "confs")
