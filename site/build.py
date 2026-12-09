"""Construit le site publié dans dist/ à partir de donnees/site.json et donnees/geo.json.

dist/index.html (template + données + schema.org), dist/img/ (images des confs affichées + logo),
dist/a-propos.html (sources, licences, hébergeur), robots.txt, sitemap.xml, llms.txt, _headers,
et via site/pages.py : pages ville, jour, ce-soir, ce-week-end, conf, 404.html, _redirects.
Usage : python3 site/build.py
"""
import html, json, os, shutil, sys
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pages import Site, iso

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, OUT = f"{R}/donnees", f"{R}/dist"
URL = "https://joincogita.com"

cities = json.load(open(f"{D}/site.json"))
os.makedirs(f"{OUT}/img", exist_ok=True)
# Pages jour, ville, conf (+ archive des confs passées) : voir site/pages.py.
site = Site(cities, f"{D}/archive-confs.json", f"{D}/img").build()

ld = []
for c in cities.values():
    for e in c["events"]:
        ld.append({"@context": "https://schema.org", "@type": "Event", "name": e["t"],
                   "startDate": iso(e["day"], e["s"]),
                   "eventStatus": "https://schema.org/EventScheduled", "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
                   "location": {"@type": "Place", "name": e["lieu"], "address": {"@type": "PostalAddress", "streetAddress": e.get("rue") or "", "addressLocality": c["label"], "addressCountry": "FR"}},
                   "isAccessibleForFree": e.get("prix") == "Gratuit", "url": URL + site.conf_url(e["id"]),
                   **({"image": f"{URL}/img/{e['id']}.jpg"} if e.get("img") else {})})
IG = "https://www.instagram.com/joincogita/"
ld.insert(0, {"@context": "https://schema.org", "@type": "Organization", "name": "Cogita!", "url": f"{URL}/", "logo": f"{URL}/img/logo.jpg", "sameAs": [IG]})

desc = "Toutes les conférences, rencontres et ciné-débats de Paris, Lyon et Marseille, jour par jour. Choisis une date, un sujet, et ressors moins bête."
head = (f'<meta name="description" content="{desc}"><link rel="canonical" href="{URL}/">'
        f'<meta property="og:title" content="Cogita! Les confs de ce soir à Paris, Lyon, Marseille"><meta property="og:description" content="{desc}">'
        f'<meta property="og:image" content="{URL}/img/logo.jpg"><meta property="og:url" content="{URL}/"><meta property="og:type" content="website">'
        f'<link rel="icon" href="img/logo.jpg">')
t = open(f"{R}/site/template.html").read()
t = t.replace("</title>", "</title>" + head, 1)
t = t.replace('<p class="foot-links">', site.nav_accueil() + '<p class="foot-links">', 1)
t = t.replace("__GEO__", open(f"{D}/geo.json").read()).replace("__CITIES__", json.dumps(cities, ensure_ascii=False)).replace("__LD__", json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"))
open(f"{OUT}/index.html", "w").write(t)

# Images : seulement celles des confs affichées (le dossier est rebâti à chaque build).
voulu = {f"{e['id']}.jpg" for c in cities.values() for e in c["events"] if e.get("img")} | site.imgs
for f in os.listdir(f"{OUT}/img"):
    if f not in voulu and f != "logo.jpg":
        os.remove(f"{OUT}/img/{f}")
for f in voulu:
    if not os.path.exists(f"{OUT}/img/{f}"):
        shutil.copy(f"{D}/img/{f}", f"{OUT}/img/{f}")
shutil.copy(f"{R}/site/static/logo.jpg", f"{OUT}/img/logo.jpg")
# Les dossiers de pages sont rebâtis à chaque build (une conf retirée ne laisse pas de page orpheline).
for d in ["conf", *cities]:
    shutil.rmtree(f"{OUT}/{d}", ignore_errors=True)
site.ecrire(OUT)

lu = datetime.now().strftime("%d/%m/%Y")
srcs = "".join(f"<h2>{html.escape(c['label'])}</h2><p>{html.escape(c['source'])}</p>" for c in cities.values())
apropos = f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>À propos et sources · Cogita!</title><meta name="description" content="D'où viennent les confs de Cogita!, licences des données et mentions légales.">
<link rel="canonical" href="{URL}/a-propos"><link rel="icon" href="img/logo.jpg">
<style>body{{margin:0;background:#F3F4FB;color:#0D0D12;font:17px/1.6 system-ui,-apple-system,sans-serif}}
header{{background:#1F3BFF;border-bottom:14px solid #F4F000;padding:28px max(5vw,16px)}}header img{{width:96px;border-radius:16px;border:3px solid #0D0D12;box-shadow:5px 5px 0 #0D0D12;transform:rotate(-5deg)}}
main{{max-width:720px;margin:0 auto;padding:32px max(5vw,16px) 80px}}h1{{font-size:clamp(32px,6vw,48px);line-height:1.05;margin:0 0 16px}}h2{{font-size:20px;margin:32px 0 6px}}
a{{color:#1F3BFF}}p{{margin:0 0 12px}}.back{{display:inline-block;margin-top:28px;font-weight:700}}</style></head><body>
<header><a href="./"><img src="img/logo.jpg" alt="Cogita! Retour à l'agenda"></a></header>
<main><h1>À propos de Cogita!</h1>
<p>Cogita! rassemble chaque nuit les conférences, rencontres et ciné-débats publiés par les lieux de Paris, Lyon et Marseille. Chaque conf renvoie vers la page de l'organisateur : c'est elle qui fait foi pour l'heure, le prix et l'inscription.</p>
<p>Les images appartiennent aux lieux et organisateurs ; elles servent seulement à illustrer leur événement.</p>
<h2>Licences des données</h2>
<p>Ville de Paris, « Que faire à Paris ? » : données sous <a href="https://opendatacommons.org/licenses/odbl/">licence ODbL</a>.</p>
<p>OpenAgenda (copie Opendatasoft) : <a href="https://www.etalab.gouv.fr/licence-ouverte-open-licence/">Licence Ouverte</a>.</p>
<p>Positions sur la carte : Base Adresse Nationale (api-adresse.data.gouv.fr) et contours geo.api.gouv.fr.</p>
{srcs}
<h2>Mentions légales</h2>
<p>Site édité par un particulier. Hébergeur : Cloudflare, Inc., 101 Townsend St, San Francisco, CA 94107, États-Unis.</p>
<p>Mis à jour le {lu}.</p>
<h2>Nous suivre</h2>
<p>Les confs à ne pas rater, chaque semaine sur Instagram : <a href="{IG}">@joincogita</a>.</p>
<a class="back" href="./">← Retour à l'agenda</a></main></body></html>"""
open(f"{OUT}/a-propos.html", "w").write(apropos)

open(f"{OUT}/robots.txt", "w").write(f"User-agent: *\nAllow: /\nSitemap: {URL}/sitemap.xml\n")
jour = site.t
urls = [("/", jour), ("/a-propos", jour)] + site.sitemap
open(f"{OUT}/sitemap.xml", "w").write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join(f"<url><loc>{URL}{u}</loc><lastmod>{m}</lastmod></url>\n" for u, m in urls) + "</urlset>\n")
n = sum(len(c["events"]) for c in cities.values())
open(f"{OUT}/llms.txt", "w").write(
    f"# Cogita!\n\n> Agenda des conférences, rencontres et ciné-débats à Paris, Lyon et Marseille, mis à jour chaque nuit ({n} confs sur 31 jours au {lu}).\n\n"
    f"- [Agenda]({URL}/): toutes les confs, par jour, sujet et prix\n"
    + "".join(f"- [Confs à {c['label']}]({URL}/{k}/): jour par jour sur 30 jours ([ce soir]({URL}/{k}/ce-soir), [ce week-end]({URL}/{k}/ce-week-end))\n" for k, c in cities.items())
    + f"- [À propos et sources]({URL}/a-propos): origine des données et licences\n- [Plan du site]({URL}/sitemap.xml)\n")
open(f"{OUT}/_headers", "w").write("/img/*\n  Cache-Control: public, max-age=604800\n/\n  Cache-Control: public, max-age=600\n")
print("dist ok :", n, "confs,", len(voulu), "images,", len(site.files), "pages générées,", len(urls), "URL dans le sitemap")
