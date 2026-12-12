"""Collecteur OpenAgenda, par la copie publique sur Opendatasoft (jeu `evenements-publics-openagenda`), sans IA.

Licence : le jeu est publié sous Licence Ouverte v1.0 (Etalab) par OpenAgenda (métadonnées du jeu, lues le
08/12/2026). Aucun champ de licence par événement n'existe dans ce jeu (ni dans `conditions_fr` ni ailleurs) :
on ne peut donc pas écarter un événement sur ce critère, on cite la source et l'agenda d'origine.

Paris, Lyon (+ Villeurbanne) et Marseille. Mêmes types que `quefaire_paris.py` : conférences, rencontres,
débats, tables rondes, séminaires, journées d'étude, ciné-débats, cafés philo, visites-conférences.
Un événement à plusieurs dates (`timings`) donne une fiche par date de la fenêtre.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _commun import en_paris, fiche, get_json, lancer, prix_txt, texte  # noqa: E402

SOURCE = "OpenAgenda"
VILLES = ["paris", "lyon", "marseille"]
API = "https://public.opendatasoft.com/api/explore/v2.1/catalog/datasets/evenements-publics-openagenda/records"
COMMUNES = {"Paris": "paris", "Lyon": "lyon", "Villeurbanne": "lyon", "Marseille": "marseille"}

PAROLE = re.compile(
    r"conf[ée]renc|rencontre(?!z)|d[ée]bat|table[- ]ronde|caf[ée][- ]?(philo|litt|d[ée]bat|ci?n[ée]|histoire|science)"
    r"|cin[ée][- ]?(club|d[ée]bat|rencontre|philo|citoyen|conf)|projection[- ](d[ée]bat|rencontre|discussion)"
    r"|cours public|visites?[- ]conf|visite avec (le |la )?commissaire|colloque|s[ée]minaire|journ[ée]e d.[ée]tude"
    r"|universit[ée] populaire|\btalks?\b|d[ée]dicace|discussion|club de lecture|ap[ée]ro litt|forum sciences"
    r"|aprèm.sciences|soir[ée]es? photographiques|entretiens?\b|conversation avec|philo|m[ée]moires? .*traces",
    re.I)
# Mots forts cherchés aussi dans le résumé court (les bibliothèques de Marseille ont un titre seul).
PAROLE_RESUME = re.compile(r"conf[ée]rence|table[- ]ronde|d[ée]bat|rencontre avec|s[ée]minaire|journ[ée]e d.[ée]tude"
                           r"|forum sciences et philosophie", re.I)
EXCLU = re.compile(
    r"^exposition|^expo\b|atelier(?!.*(d[ée]bat|conf))|plan[ée]tarium|aide aux devoirs|\bados?\b|[àa] d[ée]terminer|titre [àa] venir"
    r"|jeunesse|tout-petits|b[ée]b[ée]|kamishiba|[ée]veil musical|ludoth[èe]que|soutien num[ée]rique|fablab"
    r"|cours d.informatique|concert|spectacle|permanence|conversation en|\bformation\b|^cit[ée] des m[ée]tiers"
    r"|cv\b|emploi|entreprise|march[ée]|troc|salon\b|forum parcoursup|stage\b|^visite (guid[ée]e|en famille)",
    re.I)
AGENDAS_EXCLUS = re.compile(
    r"Shotgun|RandoDate|JASS CLUB|Saison Cabaret|Knight Clubbers|France Travail|Th[ée]âtre accessible"
    r"|D[ée]partement th[ée]âtre|Manufacture Chanson|[ée]quipes musicales|EcoNature|Hormur|The Place TO be"
    r"|Agenda France Num|appels [àa] projets|RDI, l.alli[ée]|Oriane|Centre d.Information et Documentation Jeunesse",
    re.I)
# Agendas qui saisissent l'heure locale de Paris dans un événement réglé sur le fuseau Etc/UTC : OpenAgenda les exporte
# en « …Z » et la conversion ajoute 1 h l'hiver (2 h l'été). Vu le 12/12/2026 sur l'Arc de triomphe (agenda 63547808) :
# « Triomphe, la nuit » à 17h sur paris-arc-de-triomphe.fr, 17:00Z dans le JSON OpenAgenda, affiché 18h sur Cogita.
# Seules les dates en « Z » sont relues en heure de Paris : si l'agenda corrige son fuseau, la correction s'arrête seule.
AGENDAS_HEURE_LOCALE_EN_UTC = {"63547808"}  # Arc de triomphe
# Prix absents d'OpenAgenda, lus sur paris-arc-de-triomphe.fr le 12/12/2026 (tarif adulte). Clé = fin de l'url.
PRIX_CONNUS = {"arc-de-triomphe/events/visite-conference-triomphe-la-nuit": "23,50 €",
               "arc-de-triomphe/events/guided-tour-8714410": "23,50 €",  # parcours découverte
               "arc-de-triomphe/events/visite-avec-commissaire-triomphe-la-nuit": "16 €"}
THEME_AGENDA = {"Cité des sciences": "sciences", "Étincelles du Palais": "sciences", "Palais de la découverte": "sciences",
                "Bicentenaire de la Photographie": "art"}


def _lab(x):
    try:
        return (json.loads(x) or {}).get("id") if isinstance(x, str) else (x or {}).get("id")
    except ValueError:
        return None


def arrondissement(ville, cp):
    cp = str(cp or "")
    m = {"paris": r"75(\d{3})$", "lyon": r"6900(\d)$", "marseille": r"130(\d\d)$"}.get(ville)
    m = re.match(m, cp) if m else None
    if not m:
        return None
    n = int(m.group(1)) % 100
    if not 1 <= n <= 20:
        return None
    return "1er" if n == 1 else f"{n}e"


def garder(r):
    titre = r.get("title_fr") or ""
    if not titre or AGENDAS_EXCLUS.search(r.get("originagenda_title") or ""):
        return False
    if _lab(r.get("attendancemode")) == 2:  # en ligne seulement
        return False
    if _lab(r.get("status")) in (4, 6):  # reporté, annulé
        return False
    if r.get("age_min") is not None and r["age_min"] < 12:
        return False  # jeune public
    mots = " ".join(r.get("keywords_fr") or []).lower()
    if re.search(r"enfant|jeunesse|jeune public|plan[ée]tarium", mots):
        return False
    if EXCLU.search(titre):
        return False
    resume = r.get("description_fr") or ""
    debut_long = texte(r.get("longdescription_fr"))[:400]
    return bool(PAROLE.search(titre) or PAROLE_RESUME.search(resume) or PAROLE_RESUME.search(debut_long))


def acces(r):
    if _lab(r.get("status")) == 5:
        return "Complet"
    c = (r.get("conditions_fr") or "").lower()
    if re.search(r"inscription|r[ée]servation", c) or (r.get("registration") not in (None, "", "[]")):
        return "Sur inscription"
    if re.search(r"entr[ée]e libre|sans r[ée]servation", c):
        return "Entrée libre"
    return None


def uids_publics(agenda_uid, cache={}):
    """Uids des événements à venir visibles publiquement sur openagenda.com pour cet agenda.
    La copie Opendatasoft garde aussi des événements d'agendas en accès restreint ou retirés : leur lien
    mène à « Événement introuvable » (vu le 08/12/2026 sur le club de lecture de l'Alcazar). None si la
    vérification échoue (on garde alors l'événement)."""
    if agenda_uid in cache:
        return cache[agenda_uid]
    uids, depuis = set(), 0
    try:
        while True:
            d = get_json(f"https://openagenda.com/agendas/{agenda_uid}/events.v2.json", {"size": 300, "from": depuis})
            evs = d.get("events") or []
            uids.update(str(e.get("uid")) for e in evs)
            depuis += len(evs)
            if not evs or depuis >= d.get("total", 0) or depuis >= 3000:
                break
    except Exception as e:  # réseau, agenda privé
        print(f"  openagenda : vérification impossible pour l'agenda {agenda_uid} ({e})", file=sys.stderr)
        uids = None
    cache[agenda_uid] = uids
    return uids


def lire(villes, debut, fin):
    liste = ", ".join(f'"{v}"' for v in villes)
    where = (f"location_city in ({liste}) and lastdate_end >= \"{debut.isoformat()}\" "
             f"and firstdate_begin <= \"{fin.isoformat()}T23:59:59\"")
    out, offset = [], 0
    while True:
        d = get_json(API, {"where": where, "limit": 100, "offset": offset, "order_by": "uid"})
        out += d.get("results", [])
        offset += 100
        if offset >= d.get("total_count", 0) or not d.get("results") or offset >= 9900:
            break
    return out


def collect(debut, fin):
    fiches = []
    for r in lire(list(COMMUNES), debut, fin):
        ville = COMMUNES.get(r.get("location_city"))
        if not ville or not garder(r):
            continue
        publics = uids_publics(r.get("originagenda_uid"))
        if publics is not None and str(r.get("uid")) not in publics:
            continue  # plus visible sur openagenda.com : lien mort
        try:
            timings = json.loads(r.get("timings") or "[]")
        except ValueError:
            timings = []
        heure_locale = str(r.get("originagenda_uid")) in AGENDAS_HEURE_LOCALE_EN_UTC
        lit = (lambda x: en_paris(x[:-1] if x.endswith("Z") else x)) if heure_locale else en_paris
        dans = []
        for t in timings:
            a, b = lit(t["begin"]), lit(t["end"])
            if debut <= a.date() <= fin:
                dans.append((a, b))
        if len(dans) > 8:
            continue  # plus de 2 fois par semaine : exposition ou lieu permanent, pas une conf
        agenda = r.get("originagenda_title") or ""
        theme = next((v for k, v in THEME_AGENDA.items() if k in agenda), None)
        for a, b in dans:
            fiches.append(fiche(
                ville=ville, title=r.get("title_fr"), day=a.date().isoformat(), start=a.strftime("%H:%M"),
                end=b.strftime("%H:%M") if b.date() == a.date() else None,
                lieu=r.get("location_name"), adresse=r.get("location_address"),
                arrondissement=arrondissement(ville, r.get("location_postalcode")),
                prix=prix_txt(txt=r.get("conditions_fr")) or next(
                    (v for k, v in PRIX_CONNUS.items() if (r.get("canonicalurl") or "").endswith(k)), None),
                acces=acces(r), url=r.get("canonicalurl"),
                img=r.get("image") or r.get("originalimage"),
                credit=r.get("imagecredits") or (f"{agenda} via OpenAgenda" if agenda else SOURCE),
                theme=theme, source=f"{SOURCE} ({agenda})" if agenda else SOURCE,
                resume=r.get("description_fr")))
    return fiches


if __name__ == "__main__":
    lancer(globals())
