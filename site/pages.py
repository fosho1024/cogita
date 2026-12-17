"""Pages statiques pour Google et les IA, appelées par build.py.

- /paris/ (une page par ville) : les 31 prochains jours, avec le nombre de confs
- /paris/2026-12-10 : une page par ville et par jour, de aujourd'hui à J+30
- /paris/ce-soir et /paris/ce-week-end : mêmes listes, adresses stables
- /conf/<titre>-<id> : une page par conf, données schema.org Event
- 404.html, _redirects (jours passés vers la page ville), entrées du sitemap

Une conf passée garde sa page 30 jours (bandeau « Cette conf a eu lieu », noindex, hors sitemap) pour les liens
déjà partagés, puis la page disparaît (404). L'archive des confs vues vit dans donnees/archive-confs.json
(cache de l'Action) : elle garde l'adresse de chaque conf stable et la date de dernière modification.
Rien n'est inventé : seules les données collectées sont affichées.
"""
import hashlib, html, json, os, re, unicodedata
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
URL = "https://joincogita.com"
GARDE = 30          # jours de vie d'une page de conf après sa date
HORIZON = 30        # pages jour : aujourd'hui + 30 jours
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS_C = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
TAGS = {"art": "Art", "cinema": "Ciné", "litterature": "Livres", "musique": "Musique", "histoire": "Histoire",
        "philo": "Philo", "sciences": "Sciences", "societe": "Société", "tech": "Tech"}
esc = lambda s: html.escape(s or "", quote=True)


def slugify(t, n=70):
    s = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if len(s) > n:
        s = s[:n].rsplit("-", 1)[0]
    return s or "conf"


def jour_fr(d, annee=False):
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return f"{JOURS[d.weekday()]} {'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]}" + (f" {d.year}" if annee else "")


def jour_court(d):
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return f"{JOURS[d.weekday()][:3]}. {d.day}"


def heure(hm):
    if not hm:
        return ""
    h, m = hm.split(":")
    return f"{int(h)}h{m if m != '00' else ''}"


def iso(day, hm):
    if not hm:
        return day
    y, mo, d = map(int, day.split("-"))
    h, mi = map(int, hm.split(":"))
    return datetime(y, mo, d, h, mi, tzinfo=PARIS).isoformat()


def offre(e, page):
    p = e.get("prix") or ""
    o = {"@type": "Offer", "priceCurrency": "EUR", "url": e.get("resa") or e.get("url") or page,
         "availability": "https://schema.org/SoldOut" if e.get("complet") else "https://schema.org/InStock"}
    if p == "Gratuit":
        return {**o, "price": "0"}
    m = re.fullmatch(r"(\d+(?:,\d+)?) €", p)
    if m:
        return {**o, "price": m.group(1).replace(",", ".")}
    m = re.fullmatch(r"(\d+(?:,\d+)?) à (\d+(?:,\d+)?) €", p)
    if m:
        lo, hi = (x.replace(",", ".") for x in m.groups())
        return {**o, "@type": "AggregateOffer", "lowPrice": lo, "highPrice": hi}
    return None


def adresse(e, ville):
    a = {"@type": "PostalAddress", "addressLocality": ville, "addressCountry": "FR"}
    if e.get("rue"):
        a["streetAddress"] = e["rue"]
    if e.get("cp"):
        a["postalCode"] = e["cp"]
    return a


def event_ld(e, ville, page, img):
    ld = {"@context": "https://schema.org", "@type": "Event", "name": e["t"], "url": page,
          "startDate": iso(e["day"], e.get("s")),
          "eventStatus": "https://schema.org/EventScheduled",
          "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
          "location": {"@type": "Place", "name": e["lieu"], "address": adresse(e, ville)}}
    if e.get("e") and e.get("s") and e["e"] > e["s"]:
        ld["endDate"] = iso(e["day"], e["e"])
    if e.get("lead"):
        ld["description"] = e["lead"]
    if img:
        ld["image"] = [img]
    if e.get("org"):
        ld["organizer"] = {"@type": "Organization", "name": e["org"]}
    o = offre(e, page)
    if o:
        ld["offers"] = o
    if e.get("prix") == "Gratuit":
        ld["isAccessibleForFree"] = True
    if e.get("url"):
        ld["sameAs"] = e["url"]
    return ld


def ld_tag(x):
    return '<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def fil(items):
    """Fil d'Ariane HTML + BreadcrumbList."""
    h = " <span>›</span> ".join(f'<a href="{u}">{esc(n)}</a>' if u else f"<span>{esc(n)}</span>" for n, u in items)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, **({"item": URL + u} if u else {})} for i, (n, u) in enumerate(items)]}
    return f'<nav class="fil" aria-label="Fil d\'Ariane">{h}</nav>', ld


CSS = """:root{--blue:#1F3BFF;--lemon:#F4F000;--ink:#0D0D12;--paper:#F3F4FB;--card:#FFF;--muted:#5C6178;--line:#0D0D12;
--c-art:#FF5FA2;--c-cinema:#FF3D2E;--c-litterature:#7B5CFF;--c-musique:#00B8D9;--c-histoire:#FF9F1C;--c-philo:#FFD60A;--c-sciences:#00C896;--c-societe:#FF7A59;--c-tech:#B8F400;
--display:"Bricolage Grotesque","Arial Black",system-ui,sans-serif;--ui:"Geist",system-ui,-apple-system,"Segoe UI",sans-serif;--serif:"Instrument Serif",Georgia,serif}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--paper:#0B0D1C;--card:#151833;--ink:#F2F3FA;--muted:#A3A8C3;--line:#000;color-scheme:dark}}
:root[data-theme="dark"]{--paper:#0B0D1C;--card:#151833;--ink:#F2F3FA;--muted:#A3A8C3;--line:#000;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 var(--ui);-webkit-font-smoothing:antialiased}
a{color:inherit}.w{max-width:760px;margin:0 auto;padding:0 16px}
header{background:var(--blue);border-bottom:12px solid var(--lemon);padding:16px 0 18px}
header .w{display:flex;align-items:center;gap:14px}header img{width:56px;height:56px;border-radius:12px;border:2px solid var(--line);box-shadow:3px 3px 0 var(--line);transform:rotate(-5deg);display:block}
header em{font:italic 20px var(--serif);color:var(--lemon)}
.fil{font-size:14px;color:var(--muted);margin:20px 0 8px}.fil a{color:var(--muted)}
h1{font:800 clamp(30px,7vw,46px)/1.05 var(--display);letter-spacing:-.01em;margin:6px 0 14px}
h2{font:800 22px/1.2 var(--display);margin:30px 0 10px}
.intro{font-size:17px;margin:0 0 18px}
.quick{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 20px;padding:0;list-style:none}
.quick a,.btn{display:inline-block;background:var(--card);border:2px solid var(--line);box-shadow:3px 3px 0 var(--line);border-radius:999px;padding:6px 14px;font-weight:700;text-decoration:none;font-size:15px}
.quick a[aria-current]{background:var(--lemon);color:#0D0D12}
.btn{border-radius:12px;padding:10px 16px}.btn.main{background:var(--lemon);color:#0D0D12}
.evs{list-style:none;margin:0;padding:0;display:grid;gap:12px}
.ev{display:grid;grid-template-columns:8px minmax(0,1fr);background:var(--card);border:2px solid var(--line);box-shadow:4px 4px 0 var(--line);border-radius:16px;overflow:hidden}
.ev::before{content:"";background:var(--c,var(--blue))}
.ev>div{display:grid;grid-template-columns:64px minmax(0,1fr);gap:12px;padding:12px}
.ev img,.ev .ph{width:64px;height:64px;border-radius:10px;object-fit:cover;border:2px solid var(--line);background:var(--c,var(--blue))}
.ev b{display:block;font:700 17px/1.25 var(--ui)}.ev b a{text-decoration:none}.ev b a:hover{text-decoration:underline}
.ev .h{font:700 14px var(--ui);color:var(--blue)}.ev .m{font-size:14px;color:var(--muted)}.ev .m a{color:var(--muted)}
.tag{display:inline-block;font:700 12px var(--ui);text-transform:uppercase;letter-spacing:.04em;padding:1px 8px;border-radius:999px;border:1.5px solid var(--line);background:var(--c);color:#0D0D12;margin-left:6px}
.pn{display:flex;justify-content:space-between;gap:10px;margin:28px 0 0;flex-wrap:wrap}
.days{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px}
.days a{display:block;background:var(--card);border:2px solid var(--line);box-shadow:3px 3px 0 var(--line);border-radius:12px;padding:10px 12px;text-decoration:none}
.days span{display:block;font-size:14px;color:var(--muted)}
.hero{width:100%;height:auto;max-height:520px;object-fit:cover;border-radius:18px;border:2px solid var(--line);box-shadow:5px 5px 0 var(--line);display:block}
.credit{font-size:12px;color:var(--muted);margin:6px 0 0}
dl{display:grid;grid-template-columns:auto minmax(0,1fr);gap:6px 16px;margin:18px 0}dt{font-weight:700}dd{margin:0}
.lead{font-size:18px;margin:0 0 18px}.acts{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 12px}
.passe{background:var(--lemon);color:#0D0D12;border:2px solid var(--line);border-radius:14px;padding:12px 14px;font-weight:700;margin:12px 0}
.note{font-size:14px;color:var(--muted)}
footer{margin-top:60px;background:var(--blue);color:#fff;border-top:12px solid var(--lemon);padding:28px 0 40px;font-size:15px}
footer a{color:#fff}footer p{margin:6px 0}"""

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wdth,wght@12..96,75..100,700..800&family=Instrument+Serif:ital@1&family=Geist:wght@400..700&display=swap">')


def page(titre, desc, canon, corps, lds=(), img=None, noindex=False, villes=None):
    img = img or f"{URL}/img/logo.jpg"
    pied = ""
    if villes:
        pied = "<p>" + " · ".join(f'<a href="/{k}/">Confs à {esc(v)}</a>' for k, v in villes) + "</p>"
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(titre)}</title><meta name="description" content="{esc(desc)}">{'<meta name="robots" content="noindex">' if noindex else ''}
{f'<link rel="canonical" href="{URL}{canon}">' if canon else ''}<meta name="theme-color" content="#1F3BFF"><link rel="icon" href="/img/logo.jpg">
<meta property="og:type" content="website"><meta property="og:site_name" content="Cogita!"><meta property="og:locale" content="fr_FR">
<meta property="og:title" content="{esc(titre)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{URL}{canon or '/'}">
<meta property="og:image" content="{img}"><meta name="twitter:card" content="summary_large_image">
{FONTS}<style>{CSS}</style>{''.join(ld_tag(x) for x in lds)}</head><body>
<header><div class="w"><a href="/"><img src="/img/logo.jpg" alt="Cogita! Retour à l'agenda" width="56" height="56"></a><em>Ressors moins bête.</em></div></header>
<main class="w">{corps}</main>
<footer><div class="w">{pied}<p><a href="/">L'agenda avec la carte</a> · <a href="/a-propos">À propos et sources</a> · <a href="https://www.instagram.com/joincogita/">Instagram @joincogita</a></p>
<p>Chaque nuit, Cogita! rassemble les confs publiées par les lieux. La page de l'organisateur fait foi.</p></div></footer></body></html>"""


def meta_ligne(e):
    bits = [esc(e["lieu"])]
    if e.get("arr"):
        bits.append(esc(e["arr"]))
    if e.get("prix"):
        bits.append(esc(e["prix"]))
    if e.get("acc") and e["acc"] != e.get("prix"):
        bits.append(esc(e["acc"]))
    return " · ".join(bits)


class Site:
    def __init__(self, cities, archive_path, img_dir, today=None):
        self.cities = cities
        self.today = today or datetime.now(PARIS).date()
        self.t = self.today.isoformat()
        self.img_dir = img_dir
        self.archive_path = archive_path
        self.villes = [(k, c["label"]) for k, c in cities.items()]
        self.files = {}      # chemin dans dist -> html
        self.sitemap = []    # (chemin, lastmod)
        self.imgs = set()    # images à publier
        self._archive()

    # ---------- archive : adresse stable et date de modif de chaque conf ----------
    def _archive(self):
        try:
            arc = json.load(open(self.archive_path))
        except (OSError, ValueError):
            arc = {}
        actuels = {}
        for v, c in self.cities.items():
            for e in c["events"]:
                h = hashlib.sha1(json.dumps(e, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
                a = arc.get(e["id"])
                if not a:
                    a = {"slug": f"{slugify(e['t'])}-{e['id']}", "vu": self.t, "mod": self.t}
                elif a.get("h") != h:
                    a["mod"] = self.t
                a.update(v=v, e=e, h=h)
                actuels[e["id"]] = a
        self.courants = set(actuels)
        limite = (self.today - timedelta(days=GARDE)).isoformat()
        for k, a in arc.items():
            # Gardées : confs passées depuis moins de 30 jours, et celles du jour que la source a déjà retirées
            # (beaucoup de sites enlèvent une conf dès qu'elle commence ; sans ça sa page tombait en 404 le jour même).
            # Une conf à venir qui a disparu des sources n'a plus de page.
            if k not in actuels and limite <= a["e"]["day"] <= self.t and a.get("v") in self.cities:
                actuels[k] = a
        self.arc = actuels
        os.makedirs(os.path.dirname(self.archive_path), exist_ok=True)
        json.dump(actuels, open(self.archive_path, "w"), ensure_ascii=False)

    def conf_url(self, eid):
        return f"/conf/{self.arc[eid]['slug']}"

    def img(self, e):
        if e.get("img") and os.path.exists(f"{self.img_dir}/{e['id']}.jpg"):
            self.imgs.add(f"{e['id']}.jpg")
            return f"/img/{e['id']}.jpg"
        return None

    def ligne(self, e):
        im = self.img(e)
        vis = f'<img src="{im}" alt="" loading="lazy" width="64" height="64">' if im else '<span class="ph"></span>'
        tag = f'<span class="tag">{TAGS.get(e["th"], "")}</span>' if e.get("th") in TAGS else ""
        h = heure(e.get("s"))
        src = f' · <a href="{esc(e["url"])}" rel="nofollow noopener" target="_blank">page officielle</a>' if e.get("url") else ""
        return (f'<li class="ev" style="--c:var(--c-{e.get("th", "art")})"><div>{vis}<div><span class="h">{h or "Toute la journée"}</span>{tag}'
                f'<b><a href="{self.conf_url(e["id"])}">{esc(e["t"])}</a></b><span class="m">{meta_ligne(e)}{src}</span></div></div></li>')

    def liste(self, evs):
        evs = sorted(evs, key=lambda e: (e.get("s") or "99", e["t"]))
        return '<ul class="evs">' + "".join(self.ligne(e) for e in evs) + "</ul>"

    def resume(self, evs):
        n = len(evs)
        g = sum(1 for e in evs if e.get("prix") == "Gratuit")
        th = {}
        for e in evs:
            th[e["th"]] = th.get(e["th"], 0) + 1
        sujets = ", ".join(f"{TAGS.get(k, k).lower()} {v}" for k, v in sorted(th.items(), key=lambda x: -x[1]))
        s = f"{n} {'confs, rencontres et ciné-débats' if n > 1 else 'conf'}"
        return s + (f", dont {g} gratuite{'s' if g > 1 else ''}" if g else "") + "." + (f" Sujets : {sujets}." if sujets else "")

    def quick(self, v, actif):
        items = [("Ce soir", f"/{v}/ce-soir"), ("Ce week-end", f"/{v}/ce-week-end"), ("Tous les jours", f"/{v}/")]
        return '<ul class="quick">' + "".join(
            f'<li><a href="{u}"{" aria-current=page" if u == actif else ""}>{n}</a></li>' for n, u in items) + "</ul>"

    # ---------- pages ----------
    def build(self):
        jours = [(self.today + timedelta(days=i)).isoformat() for i in range(HORIZON + 1)]
        for v, c in self.cities.items():
            lab = c["label"]
            par_jour = {}
            for e in c["events"]:
                par_jour.setdefault(e["day"], []).append(e)
            # pages jour
            for i, d in enumerate(jours):
                evs = par_jour.get(d, [])
                titre = f"Conférences à {lab} ce {jour_fr(d)}"
                fl, fld = fil([("Cogita!", "/"), (lab, f"/{v}/"), (jour_fr(d), None)])
                intro = (self.resume(evs) + " Mis à jour chaque nuit." if evs else
                         "Aucune conf repérée ce jour-là pour l'instant. La liste se met à jour chaque nuit.")
                pn = '<nav class="pn">'
                pn += f'<a class="btn" href="/{v}/{jours[i - 1]}">← {jour_fr(jours[i - 1])}</a>' if i else "<span></span>"
                pn += f'<a class="btn" href="/{v}/{jours[i + 1]}">{jour_fr(jours[i + 1])} →</a>' if i < HORIZON else ""
                pn += "</nav>"
                corps = (f'{fl}<h1>{esc(titre)}</h1>{self.quick(v, None)}<p class="intro">{intro}</p>'
                         + (self.liste(evs) if evs else "")
                         + f'{pn}<p class="note"><a href="/#{d}">Voir ce jour sur la carte</a></p>')
                lds = [fld]
                if evs:
                    lds.append({"@context": "https://schema.org", "@type": "ItemList", "name": titre, "itemListElement": [
                        {"@type": "ListItem", "position": k + 1, "url": URL + self.conf_url(e["id"])}
                        for k, e in enumerate(sorted(evs, key=lambda e: (e.get("s") or "99", e["t"])))]})
                desc = f"{intro} Heure, lieu, prix et lien de chaque conf à {lab} le {jour_fr(d, True)}."
                self.files[f"{v}/{d}.html"] = page(f"{titre} · Cogita!", desc[:300], f"/{v}/{d}", corps, lds,
                                                   noindex=not evs, villes=self.villes)
                if evs:
                    self.sitemap.append((f"/{v}/{d}", self.t))
            # ce soir
            # ce soir : même règle que l'agenda (dès 17h, ou sans heure)
            evs = [e for e in par_jour.get(self.t, []) if not e.get("s") or e["s"] >= "17:00"]
            titre = f"Conférences ce soir à {lab}"
            fl, fld = fil([("Cogita!", "/"), (lab, f"/{v}/"), ("Ce soir", None)])
            intro = (self.resume(evs) if evs else "Aucune conf repérée ce soir.") + f" Dès 17h, le {jour_fr(self.t)}. Mis à jour chaque nuit."
            corps = (f'{fl}<h1>{esc(titre)}</h1>{self.quick(v, f"/{v}/ce-soir")}<p class="intro">{intro}</p>'
                     + (self.liste(evs) if evs else "")
                     + f'<nav class="pn"><a class="btn" href="/{v}/{self.t}">Toute la journée</a><a class="btn" href="/{v}/{jours[1]}">Demain, {jour_fr(jours[1])} →</a></nav>')
            self.files[f"{v}/ce-soir.html"] = page(f"Conférences ce soir à {lab} · Cogita!",
                                                   f"Les confs, rencontres et ciné-débats à {lab} ce soir. {intro}"[:300],
                                                   f"/{v}/ce-soir", corps, [fld], villes=self.villes)
            self.sitemap.append((f"/{v}/ce-soir", self.t))
            # ce week-end (même règle que l'agenda : vendredi dès 17h, samedi, dimanche)
            dw = self.today.weekday()
            sam = self.today - timedelta(days=1) if dw == 6 else self.today + timedelta(days=(5 - dw) % 7)
            ven, dim = sam - timedelta(days=1), sam + timedelta(days=1)
            blocs, tous = "", []
            for d, filtre in ((ven, lambda e: not e.get("s") or e["s"] >= "17:00"), (sam, None), (dim, None)):
                if d < self.today:
                    continue
                evs = [e for e in par_jour.get(d.isoformat(), []) if not filtre or filtre(e)]
                tous += evs
                lib = jour_fr(d) + (" soir" if d == ven else "")
                blocs += f'<h2><a href="/{v}/{d.isoformat()}">{lib.capitalize()}</a></h2>' + (self.liste(evs) if evs else '<p class="note">Rien de repéré pour l\'instant.</p>')
            fl, fld = fil([("Cogita!", "/"), (lab, f"/{v}/"), ("Ce week-end", None)])
            intro = self.resume(tous) if tous else "Aucune conf repérée ce week-end pour l'instant."
            corps = f'{fl}<h1>Conférences à {esc(lab)} ce week-end</h1>{self.quick(v, f"/{v}/ce-week-end")}<p class="intro">{intro}</p>{blocs}'
            self.files[f"{v}/ce-week-end.html"] = page(f"Conférences ce week-end à {lab} · Cogita!",
                                                       f"Les confs, rencontres et ciné-débats à {lab} ce week-end, du vendredi soir au dimanche. {intro}"[:300],
                                                       f"/{v}/ce-week-end", corps, [fld], villes=self.villes)
            self.sitemap.append((f"/{v}/ce-week-end", self.t))
            # page ville
            fl, fld = fil([("Cogita!", "/"), (lab, None)])
            n = sum(len(par_jour.get(d, [])) for d in jours)
            cases = "".join(
                f'<li><a href="/{v}/{d}"><b>{jour_fr(d).capitalize()}</b><span>{len(par_jour.get(d, []))} conf{"s" if len(par_jour.get(d, [])) > 1 else ""}</span></a></li>'
                for d in jours)
            corps = (f'{fl}<h1>Conférences à {esc(lab)}</h1>{self.quick(v, f"/{v}/")}'
                     f'<p class="intro">{n} confs, rencontres et ciné-débats à {esc(lab)} d\'ici au {jour_fr(jours[-1])}. Choisis un jour.</p>'
                     f'<ul class="days">{cases}</ul><p class="note">Sources : {esc(c.get("source", ""))}</p>')
            self.files[f"{v}/index.html"] = page(f"Conférences à {lab} : l'agenda jour par jour · Cogita!",
                                                 f"{n} conférences, rencontres et ciné-débats à {lab} sur les 30 prochains jours, jour par jour, avec heure, lieu et prix.",
                                                 f"/{v}/", corps, [fld], villes=self.villes)
            self.sitemap.append((f"/{v}/", self.t))
        # pages conf
        for eid, a in self.arc.items():
            self.conf(a)
        # 404 et jours passés
        self.files["404.html"] = page("Page introuvable · Cogita!", "Cette page n'existe pas ou plus.", None,
                                      "<h1>Cette page n'existe plus</h1><p class=intro>Une conf passée ou une adresse mal tapée. Les confs à venir :</p>"
                                      + '<ul class="quick">' + "".join(f'<li><a href="/{k}/ce-soir">Ce soir à {esc(l)}</a></li>' for k, l in self.villes) + "</ul>",
                                      noindex=True, villes=self.villes)
        red = [f"/{v}/{(self.today - timedelta(days=i)).isoformat()} /{v}/ 302" for v in self.cities for i in range(1, GARDE + 1)]
        self.files["_redirects"] = "\n".join(red) + "\n"
        return self

    def conf(self, a):
        e, v = a["e"], a["v"]
        c = self.cities[v]
        lab, canon = c["label"], f"/conf/{a['slug']}"
        passe = e["day"] < self.t
        cachee = passe or e["id"] not in self.courants  # retirée de sa source : noindex et hors sitemap, sans dire « a eu lieu »
        im = self.img(e)
        img_abs = URL + im if im else None
        h = heure(e.get("s"))
        quand = jour_fr(e["day"], True) + (f", {h}" if h else "") + (f" à {heure(e['e'])}" if h and e.get("e") and e["e"] > e["s"] else "")
        lien_jour = f"/{v}/{e['day']}" if not passe else f"/{v}/"
        fl, fld = fil([("Cogita!", "/"), (lab, f"/{v}/"), (jour_fr(e["day"]), None if passe else lien_jour), (e["t"][:60], None)])
        ou = ", ".join(x for x in [e["lieu"], e.get("rue"), e.get("cp"), e.get("arr"), lab] if x)
        dl = f"<dt>Quand</dt><dd>{esc(quand)}</dd><dt>Où</dt><dd>{esc(ou)}</dd>"
        if e.get("prix"):
            dl += f"<dt>Prix</dt><dd>{esc(e['prix'])}</dd>"
        if e.get("acc"):
            dl += f"<dt>Accès</dt><dd>{esc(e['acc'])}</dd>"
        if e.get("org"):
            dl += f"<dt>Organisé par</dt><dd>{esc(e['org'])}</dd>"
        if e.get("th") in TAGS:
            dl += f"<dt>Sujet</dt><dd>{TAGS[e['th']]}</dd>"
        acts = ""
        if e.get("url"):
            acts += f'<a class="btn main" href="{esc(e["url"])}" rel="noopener" target="_blank">Page officielle ↗</a>'
        if e.get("resa") and not passe:
            acts += f'<a class="btn" href="{esc(e["resa"])}" rel="noopener" target="_blank">Réserver ↗</a>'
        bandeau = ""
        if passe:
            bandeau = f'<p class="passe">Cette conf a eu lieu le {jour_fr(e["day"])}. <a href="/{v}/ce-soir">Voir les confs de ce soir à {esc(lab)}</a></p>'
        elif e.get("complet"):
            bandeau = '<p class="passe">Complet d\'après l\'organisateur.</p>'
        meme = [x for x in c["events"] if x["day"] == (e["day"] if not passe else self.t) and x["id"] != e["id"]]
        meme = sorted(meme, key=lambda x: (x["th"] != e["th"], x.get("s") or "99"))[:5]
        autres = ""
        if meme:
            t2 = f"Aussi le {jour_fr(e['day'])} à {lab}" if not passe else f"Ce soir à {lab}"
            autres = f'<h2>{esc(t2)}</h2>{self.liste(meme)}<p><a class="btn" href="{"/" + v + "/" + (e["day"] if not passe else "ce-soir")}">Toutes les confs de ce jour →</a></p>'
        hero = (f'<img class="hero" src="{im}" alt="{esc(e["t"])}">'
                + (f'<p class="credit">Photo : {esc(e["credit"])}</p>' if e.get("credit") else "")) if im else ""
        corps = (f"{fl}{bandeau}{hero}<h1>{esc(e['t'])}</h1>" + (f'<p class="lead">{esc(e["lead"])}</p>' if e.get("lead") else "")
                 + f'<dl>{dl}</dl><div class="acts">{acts}</div><p class="note">Infos reprises de la page de l\'organisateur, qui fait foi pour l\'heure, le prix et l\'inscription.</p>{autres}')
        desc = f"{quand}, {e['lieu']}" + (f" ({e['arr']})" if e.get("arr") else "") + f", {lab}." + (f" {e['prix']}." if e.get("prix") else "") + (f" {e['lead']}" if e.get("lead") else "")
        if len(desc) > 160:
            desc = desc[:157].rsplit(" ", 1)[0] + "…"
        lds = [fld, event_ld(e, lab, URL + canon, img_abs)]
        titre = f"{e['t']} · {jour_court(e['day'])} {MOIS_C[int(e['day'][5:7]) - 1]}, {lab}"
        self.files[f"conf/{a['slug']}.html"] = page(titre, desc, canon, corps, lds, img=img_abs, noindex=cachee, villes=self.villes)
        if not cachee:
            self.sitemap.append((canon, a["mod"]))

    def ecrire(self, out):
        for p, contenu in self.files.items():
            os.makedirs(os.path.dirname(f"{out}/{p}") or out, exist_ok=True)
            open(f"{out}/{p}", "w").write(contenu)

    def nav_accueil(self):
        """Liens crawlables pour le pied de l'accueil (pas seulement en JS)."""
        lignes = []
        for v, lab in self.villes:
            jours = [(self.today + timedelta(days=i)).isoformat() for i in range(7)]
            lignes.append(f'<p><b>{esc(lab)}</b> : <a href="/{v}/ce-soir">ce soir</a> · <a href="/{v}/ce-week-end">ce week-end</a> · '
                          + " · ".join(f'<a href="/{v}/{d}">{jour_court(d)}</a>' for d in jours[1:])
                          + f' · <a href="/{v}/">tous les jours</a></p>')
        return ('<style>.foot-days a{color:#fff;text-decoration:underline;text-underline-offset:3px}</style><nav class="foot-days" aria-label="Confs jour par jour" style="max-width:760px;margin:28px auto 0;padding:0 16px;color:#fff;font:500 15px/1.7 var(--ui,system-ui);text-align:center">'
                + "".join(lignes) + "</nav>")
