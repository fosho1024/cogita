"""Collecteur « Que faire à Paris ? » (open data Ville de Paris, licence ODbL), sans IA.

API Opendatasoft, jeu `que-faire-a-paris-`, sans clé. On filtre côté API sur la fenêtre de dates,
puis côté script sur le type d'événement (conférences, rencontres, débats, lectures, tables rondes,
projections-débats, visites-conférences, cours publics, cafés littéraires ou philo).
Un événement récurrent donne une fiche par date de la fenêtre (champ `occurrences`).

Valeurs réelles de `qfap_tags` vues le 08/12/2026 sur la fenêtre de 30 jours (1 974 événements) :
Enfants, Atelier, Loisirs, Expo, Concert, Théâtre, Sport, Histoire, Art contemporain, Littérature,
Spectacle musical, Balade urbaine, Conférence (102), Solidarité, Danse, Photo, Festival, Nature,
Peinture, Ecrans, Santé, Humour, Gourmand, Nuit, Cirque, Sciences, Innovation, LGBT, BD, Handicap,
Salon, Numérique, Senior, Street-art, Prévention, Brocante.
"""
import datetime as dt
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import fiche, get_json, lancer, texte  # noqa: E402

SOURCE = "Que faire à Paris (Ville de Paris, ODbL)"
VILLES = ["paris"]
API = "https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/que-faire-a-paris-/records"

# Titre qui dit clairement « on vient écouter quelqu'un parler ».
PAROLE = re.compile(
    r"conf[ée]renc|rencontre(?!z)|d[ée]bat|table[- ]ronde|caf[ée][- ](philo|litt|d[ée]bat|ci?n[ée]|histoire|science)"
    r"|cin[ée][- ](club|d[ée]bat|rencontre|philo|conf)|projection[- ](d[ée]bat|rencontre|discussion)"
    r"|cours public|visites?[- ]conf|colloque|s[ée]minaire|journ[ée]e d.[ée]tude|universit[ée] populaire"
    r"|\btalks?\b|d[ée]dicace|discussion|lecture|club de lecture|book ?club|ap[ée]ro litt"
    r"|veill[ée]e po[ée]tique|pr[ée]sentation (de l.ouvrage|de son livre|du livre)|master ?class"
    r"|jeudis? de l.actualit|mardis de l.histoire|philo|entretiens? avec|conversation avec|[ée]coute musicale",
    re.I)
# Projection : gardée seulement s'il y a une prise de parole annoncée.
PROJECTION = re.compile(r"projection|cin[ée]|film|avant[- ]premi", re.I)
APRES_FILM = re.compile(r"d[ée]bat|rencontre|en pr[ée]sence|[ée]change avec|discussion|suivie? d.un|q ?& ?a|questions?[- ]r[ée]ponses",
                        re.I)
# Titres écartés quoi qu'il arrive.
EXCLU = re.compile(
    r"r[ée]union publique|conseil de quartier|groupe de parole|conversation(?! avec)|permanence|\bformation\b"
    r"|march[ée]s? de no[eë]l|match d.impro|^spectacle|^agenda\b|^l.agenda|les [ée]v[èé]nements du|tout le programme"
    r"|^programme|la programmation|workshop|soir[ée]e prestige|entrepreneurs|lecture.*(b[ée]b[ée]|tout-petits|0-3 ans)|ados\b|jeunesse",
    re.I)
SCENE = {"Concert", "Spectacle musical", "Théâtre", "Humour", "Cirque", "Danse"}
THEMES = {"Ecrans": "cinema", "Littérature": "litterature", "BD": "litterature", "Histoire": "histoire",
          "Sciences": "sciences", "Art contemporain": "art", "Peinture": "art", "Photo": "art", "Street-art": "art",
          "Numérique": "tech", "Innovation": "tech", "Concert": "musique", "Spectacle musical": "musique"}
VILLE_OK = ("75", "92", "93", "94")  # Paris et petite couronne


def arrondissement(cp):
    m = re.match(r"75(\d{3})$", str(cp or ""))
    if not m:
        return None
    n = int(m.group(1)) % 100  # 75116 → 16
    if not 1 <= n <= 20:
        return None
    return "1er" if n == 1 else f"{n}e"


def prix(r):
    t = r.get("price_type")
    detail = texte(r.get("price_detail"))
    if t == "gratuit":
        return "Gratuit"
    if t == "gratuit sous condition":
        return "Gratuit sous condition"
    if t == "payant":
        v = sorted({float(x.replace(",", ".")) for x in re.findall(r"(\d+(?:[.,]\d{1,2})?)\s*(?:€|euros?)", detail)})
        f = lambda n: str(int(n)) if n == int(n) else str(n).replace(".", ",")
        if not v:
            return "Payant"
        return f"{f(v[0])} €" if len(v) == 1 else f"{f(v[0])} à {f(v[-1])} €"
    return None


def acces(r):
    if re.search(r"\bcomplet\b", (r.get("title") or "") + " " + texte(r.get("price_detail")), re.I):
        return "Complet"
    return {"obligatoire": "Sur inscription", "conseillée": "Résa conseillée", "non": "Entrée libre"}.get(
        r.get("access_type"))


def nom_lieu(r):
    """Nom du lieu : `address_name`, sauf quand c'est une consigne d'accès (« Accès pour les personnes… »)."""
    bad = re.compile(r"^(acc[eè]s|entr[ée]e)\b", re.I)
    nom = r.get("address_name")
    if nom and not bad.match(nom):
        return nom
    locs = sorted(r.get("locations") or [], key=lambda l: l.get("location_type") != "service")
    for l in locs:
        if l.get("address_name") and not bad.match(l["address_name"]):
            return l["address_name"]
    return r.get("contact_organisation_name") or nom


def theme(tags):
    t = {THEMES[x] for x in tags if x in THEMES}
    return t.pop() if len(t) == 1 else None


def garder(r, hubs):
    titre = r.get("title") or ""
    tags = {t.strip() for t in (r.get("qfap_tags") or "").split(";") if t.strip()}
    public = r.get("audience") or ""
    if r.get("url") in hubs or EXCLU.search(titre) or "Enfants" in tags:
        return False
    if public and "adultes" not in public and not public.startswith("Tout public"):
        return False  # public enfants ou jeunes seulement
    corps = " ".join([r.get("lead_text") or "", texte(r.get("description"))])
    if re.search(r"jeune public|en famille", corps, re.I):
        return False  # goûter philo pour enfants, journée familles
    parole = bool(PAROLE.search(titre))
    if re.search(r"concert|\bDJ\b", titre, re.I) and not re.search(r"conf[ée]ren|rencontre|d[ée]bat", titre, re.I):
        return False
    if not parole and (tags & {"Concert", "Spectacle musical"} or (tags & SCENE and "Conférence" not in tags)):
        return False  # concert, spectacle, danse sans prise de parole annoncée
    if (re.match(r"exposition|expo\b", titre, re.I) or "Expo" in tags) and \
            not re.search(r"conf[ée]ren|d[ée]bat|rencontre avec|table[- ]ronde|discussion|talk", titre, re.I):
        return False  # exposition ou visite guidée d'exposition sans prise de parole annoncée
    if "Conférence" in tags or parole:
        return True
    if "Ecrans" in tags or PROJECTION.search(titre):
        return bool(APRES_FILM.search(titre + " " + corps))
    return False


def dates(r):
    """Liste de (debut, fin) en heure locale naïve. Les décalages horaires écrits dans `occurrences`
    et `date_start` sont faux (heure locale étiquetée +02:00 ou +00:00) : on garde l'heure affichée."""
    occ = r.get("occurrences") or ""
    res = []
    for bloc in occ.split(";"):
        if "_" not in bloc:
            continue
        a, b = bloc.split("_", 1)
        try:
            res.append((dt.datetime.fromisoformat(a[:19]), dt.datetime.fromisoformat(b[:19])))
        except ValueError:
            pass
    if not res and r.get("date_start"):
        a = dt.datetime.fromisoformat(r["date_start"][:19])
        b = dt.datetime.fromisoformat((r.get("date_end") or r["date_start"])[:19])
        res.append((a, b))
    return res


def lire(debut, fin):
    where = f'date_end >= "{debut.isoformat()}" and date_start <= "{fin.isoformat()}T23:59:59"'
    out, offset = [], 0
    while True:
        d = get_json(API, {"where": where, "limit": 100, "offset": offset, "order_by": "date_start"})
        out += d.get("results", [])
        offset += 100
        if offset >= d.get("total_count", 0) or not d.get("results") or offset >= 9900:
            break
    return out


def collect(debut, fin):
    recs = lire(debut, fin)
    # Fiches « programme » (pages qui regroupent d'autres événements) : on les écarte.
    hubs = set()
    for r in recs:
        hubs.update(re.findall(r"\((https://www\.paris\.fr/evenements/[^)]+)\)", r.get("programs") or ""))
    fiches = []
    for r in recs:
        cp = str(r.get("address_zipcode") or "")
        if not cp.startswith(VILLE_OK) or not garder(r, hubs):
            continue
        tags = [t.strip() for t in (r.get("qfap_tags") or "").split(";")]
        ville_txt = (r.get("address_city") or "").strip()
        adresse = r.get("address_street")
        if adresse and not cp.startswith("75") and ville_txt:
            adresse = f"{adresse}, {cp} {ville_txt}"
        dans = [(a, b) for a, b in dates(r) if debut <= a.date() <= fin]
        if len(dans) > 8:
            continue  # plus de 2 fois par semaine : exposition ou lieu permanent, pas une conf
        for a, b in dans:
            journee = a.time() == dt.time(0, 0) and b.time() in (dt.time(0, 0), dt.time(23, 59))
            fiches.append(fiche(
                ville="paris", title=r.get("title"), day=a.date().isoformat(),
                start=None if journee else a.strftime("%H:%M"),
                end=None if journee or b.date() != a.date() else b.strftime("%H:%M"),
                lieu=nom_lieu(r), adresse=adresse, arrondissement=arrondissement(cp),
                prix=prix(r), acces=acces(r), url=r.get("url"), img=r.get("cover_url"),
                credit=r.get("cover_credit") or SOURCE, theme=theme(tags), source=SOURCE,
                resume=r.get("lead_text")))
    return fiches


if __name__ == "__main__":
    lancer(globals())
