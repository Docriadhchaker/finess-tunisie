"""Reconstruit l'édition approuvée à partir des sources figées. Les rapprochements restent réversibles."""

import argparse
import csv
import hashlib
import json
import uuid
from collections import Counter
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import TypeAdapter

from ingestion import comparer, importer, normaliser
from modeles import DATE, VERSION_DONNEES, Fiche, Id

BASE = Path(__file__).resolve().parent
ROOT = BASE / "sources"

# Le bloc de l'édition 1.1.0 reste en tête du registre. Les ajouts vont à la fin.
NB_IDENTITES_PUBLIEES = 1749
EMPREINTE_IDENTITES = "4a5d40adeb41f88fe3614be3977ac461c285b6587cba9d06858c5b7e2b37837a"

# Date du document et clé dans references.json. La date d'effet reste indépendante.
TEXTES_JURIDIQUES = {
    "1991-91": ("1991-11-16", "fin"),
    "1992-56": ("1992-06-09", "fin"),
    "1993-116": ("1993-11-22", "fin"),
    "1994-121": ("1994-11-21", "fin"),
    "1998-1142": ("1998-05-18", "fin"),
    "2007-1224": ("2007-05-14", "fin"),
    "2010-2345": ("2010-09-14", "fin"),
    "2024-106": ("2024-02-02", "jort20"),
    "2024-107": ("2024-02-02", "jort20"),
    "2024-108": ("2024-02-02", "jort20"),
    "2024-109": ("2024-02-02", "jort20"),
    "2024-232": ("2024-04-29", "jort57"),
    "2024-233": ("2024-04-29", "jort57"),
    "2024-234": ("2024-04-29", "jort57"),
}


def load(n):
    return json.loads((ROOT / n).read_text("utf-8-sig"))


def save(p, o):
    p.write_text(
        json.dumps(o, ensure_ascii=False, indent=1) + "\n", "utf8", newline="\n"
    )


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check(v, msg):
    if not v:
        raise ValueError(msg)


def charger_identifiants(path):
    """Vérifie les associations publiées avant toute attribution de clé."""
    check(
        path.is_file(), "Registre identifiants.json absent, restaurer la copie publiée"
    )

    def sans_doublon(paires):
        mapping = dict(paires)
        check(len(mapping) == len(paires), "Référence dupliquée dans identifiants.json")
        return mapping

    ids = json.loads(path.read_bytes(), object_pairs_hook=sans_doublon)
    check(isinstance(ids, dict), "Registre identifiants.json invalide")
    publiees = dict(islice(ids.items(), NB_IDENTITES_PUBLIEES))
    canonique = json.dumps(publiees, sort_keys=True, separators=(",", ":")).encode()
    check(
        hashlib.sha256(canonique).hexdigest() == EMPREINTE_IDENTITES,
        "Identités TN-FINESS publiées supprimées ou modifiées dans identifiants.json",
    )
    return TypeAdapter(dict[str, Id]).validate_python(ids)


def csvout(path, rows):
    def cell(v):
        if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + v
        return v

    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], delimiter=";")
        w.writeheader()
        for r in rows:
            w.writerow({k: cell(v) for k, v in r.items()})


def controle_sources(base, meta):
    """Vérifie les 1 571 lignes brutes sans se fier au seul rang de fichier."""
    delivered = {}
    for filename in ["csb.json", "hc.csv", "eps.csv"]:
        k = filename.split(".")[0]
        check(
            sha(ROOT / filename) == meta[k]["sha256"], "Nouvelle source à examiner " + k
        )
        obs = importer(ROOT / filename, meta[k]["url"], {"categorie": k.upper()})
        covered = []
        for v in base:
            if v["source"] != k:
                continue
            for rank in v["rangs"]:
                z = obs[rank - 1]
                check(
                    z["categorie"] == v["categorie"]
                    and normaliser(z["nom_fr"]) == normaliser(v["nom_fr"]),
                    v["reference"],
                )
                if k == "csb":
                    g = normaliser(z["gouvernorat"])
                    check(
                        g == normaliser(v["gouvernorat"])
                        or (g == "kef" and v["code_gouv_sante"] == "33"),
                        "Gouvernorat modifié",
                    )
                else:
                    check(
                        str(z["code_gouv_sante"]) == v["code_gouv_sante"],
                        "Code santé modifié",
                    )
                for col in ("delegation", "code_postal", "adresse"):
                    check(
                        normaliser(z[col]) == normaliser(v[col]),
                        v["reference"] + " " + col,
                    )
                covered.append(rank)
            delivered[v["reference"]] = v
        check(
            sorted(covered) == list(range(1, len(obs) + 1)), "Rang absent ou réutilisé"
        )
    check(len(delivered) == 1565, "Clés initiales altérées")


def build(out, new_ids=False):
    frozen = ROOT / "identifiants.json"
    ids = charger_identifiants(frozen)
    nb_initial = len(ids)
    meta = load("sources.json")
    refs = load("references.json")
    data = load("v1.json")
    dec = load("decisions.json")
    geom = load("points_osm.json")
    controle_sources(data, meta)
    gov = {r["code_gouv_sante"]: r for r in load("territoires.json")}
    decisions = {r["reference"]: r for r in dec}
    check(len(decisions) == len(dec) and len(gov) == 24, "Clés dupliquées")

    def ident(kind, k):
        anchor = kind + ":" + k
        if anchor not in ids:
            check(new_ids, "Nouvelle identité non approuvée " + anchor)
            ids[anchor] = "TN-FINESS-" + kind + "-" + uuid.uuid4().hex
        return ids[anchor]

    def event(dim, val, url, date_doc=None):
        return {
            "dimension": dim,
            "valeur": val,
            "source_url": url,
            "date_document": date_doc,
            "date_verification": DATE,
        }

    index = {}
    for raw in data:
        r = dict(raw)
        k = r["reference"]
        cat = r["categorie"]
        url = meta[r["source"]]["url"]
        check(k not in index, "Référence déjà attribuée")
        r.update(
            tn_finess_id=ident("EG", k),
            categorie_source=cat,
            facility_type=cat,
            care_level=1 if cat in ("CSB", "HC") else None,
            date_verification=DATE,
            sources=[url],
            historique=[event("categorie", cat, url, r["date_ressource"])],
            alias=[],
        )
        index[k] = r
    for key, d in decisions.items():
        g = d["code_gouv_sante"]
        unit = d["categorie"] == "UNITE"
        tag = "UN" if unit else "EG"
        web = d["annuaire"]
        sources = d["sources"]
        if key not in index:
            tnid = ident(tag, key)
            index[key] = {
                "id": tnid,
                "tn_finess_id": tnid,
                "reference": key,
                "code_gouv_sante": g,
                "gouvernorat": gov[g]["nom_fr"],
                "perimetre": "unite" if unit else "socle",
                "source": "annuaire_ms"
                if web
                else "jort"
                if key.startswith("JO-")
                else "portail_ms",
                "categorie_source": web.split("-")[1] if web else d["categorie"],
                "sources": [],
                "historique": [],
                "alertes": [],
                "alias": [],
            }
        r = index[key]
        r["date_verification"] = DATE
        hist = r["historique"]
        check(g == r["code_gouv_sante"], "Gouvernorat divergent")
        if web:
            hist.append(event("categorie", web.split("-")[1], sources[0]))
        if r.get("nom_fr") and r["nom_fr"] != d["nom_fr"]:
            r["alias"].append(r["nom_fr"])
        if key == "EPS-0013":
            r["alias"].append("Institut national de neurologie")
        r.update(
            {
                k: d[k]
                for k in (
                    "categorie",
                    "facility_type",
                    "care_level",
                    "legal_status",
                    "university_status",
                    "nom_fr",
                    "nom_ar",
                )
            }
        )
        r["sources"] = list(dict.fromkeys(r["sources"] + sources))
        if d["declaration_portail"]:
            for url in sources:
                if "www.sante.tn/" in url:
                    hist.append(event("classe_portail", d["declaration_portail"], url))
        if d["ligne_lf2026"]:
            line = d["ligne_lf2026"]
            hist.append(
                event(
                    "budget",
                    f"LF 2026, ligne {line}"
                    + (" · libellé régional" if 181 <= line <= 185 else ""),
                    refs["lf26"],
                    "2025-12-12",
                )
            )
        if key in ["WEB-HR-41-002", "WEB-HR-31-003"]:
            r["care_level"] = None
        if d["alerte"]:
            r["alertes"].append(d["alerte"])
        if key in ["HC-0048", "HC-0060"]:
            r["alertes"] = [a for a in r["alertes"] if a != "classement_a_revoir"]
            hist.append(
                event(
                    "decision",
                    "HR retenu, ancienne classification HC conservée",
                    refs["tabarka"],
                )
            )
        if key == "WEB-HR-42-001":
            hist.append(event("nom", d["nom_fr"], refs["kasserine"], "2023-04-19"))
        if key == "HC-0055":
            hist.append(
                event(
                    "decision",
                    "HC au portail de la Santé, HR dans le document de performance 2024",
                    refs["hamma"],
                )
            )
        if d["legal_status"]:
            law = d["texte"]
            check(
                law in TEXTES_JURIDIQUES,
                f"Texte juridique non documenté pour {key} ({law})",
            )
            date_doc, source = TEXTES_JURIDIQUES[law]
            legal = refs.get(source)
            check(
                legal and legal in sources,
                f"Source juridique absente pour {key} ({law})",
            )
            r["entite_juridique"] = {
                "id": ident("EJ", key + "@" + law),
                "nom": r["nom_fr"],
                "legal_status": d["legal_status"],
                "texte_creation": law,
                "source_url": legal,
                "date_verification": DATE,
            }
            hist.append(
                event(
                    "statut_juridique", d["legal_status"] + " · " + law, legal, date_doc
                )
            )
        if d["parent"]:
            r["rattachement_id"] = ident("EG", d["parent"])
            hist.append(
                event(
                    "rattachement",
                    d["parent"],
                    refs["beja"] if key.endswith("31-003") else refs["aghlabites"],
                )
            )
    # Cette ancienne observation ne suffit pas à établir l'existence d'un second hôpital.
    archived = index["HC-0070"]
    archived["perimetre"] = "revue"
    archived["alertes"].append("identite_a_departager")
    archived["sources"].append(refs["lf26"])
    archived["historique"].append(
        event(
            "decision",
            "Doublon potentiel de HC-0097. Pas de fusion. Hors agrégats.",
            refs["lf26"],
        )
    )
    canonical = []
    units = []
    quarantine = []
    for x in index.values():
        v = Fiche.model_validate(x).model_dump(mode="json")
        (
            units
            if v["perimetre"] == "unite"
            else quarantine
            if v["perimetre"] == "revue"
            else canonical
        ).append(v)
    canonical.sort(
        key=lambda r: (
            r["code_gouv_sante"],
            r["categorie"],
            normaliser(r["nom_fr"]),
            r["id"],
        )
    )
    features = []
    xy = {}
    for p in geom:
        k = p["ref"]
        rec = index[k]
        lon, lat = p["xy"]
        check(
            k not in xy
            and rec["perimetre"] == "socle"
            and 30 < lat < 38
            and 7 < lon < 12,
            "Géométrie non admissible",
        )
        s = {
            "id": ident("SI", p["osm"]),
            "longitude": lon,
            "latitude": lat,
            "osm": p["osm"],
            "nom_osm": p["nom"],
            "nom_ar_osm": p["nom_ar"],
            "date_objet": p["date_objet"],
            "methode": p["methode"],
            "source_url": "https://www.openstreetmap.org/" + p["osm"],
        }
        from modeles import Site

        s = Site(**s).model_dump(mode="json")
        xy[k] = {"latitude": lat, "longitude": lon}

        features.append(
            {
                "type": "Feature",
                "id": p["osm"],
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {
                    "id_fiche": rec["id"],
                    "tn_finess_id": rec["tn_finess_id"],
                    "site_id": s["id"],
                    "nom_osm": s["nom_osm"],
                    "nom_ar_osm": s["nom_ar_osm"],
                    "lien": s["source_url"],
                    "date_objet": s["date_objet"],
                    "methode": s["methode"],
                    "statut": "rapprochement_indicatif",
                },
            }
        )
    check(len(ids) == len(set(ids.values())), "Collision TN-FINESS")
    check(
        len({p["id"] for p in features})
        == len({tuple(p["geometry"]["coordinates"]) for p in features})
        == 109,
        "Collision géographique",
    )
    check(len({v["id"] for v in index.values()}) == len(index) == 1610, "Perte de clés")
    check(
        len(units) == 2 and len(quarantine) == 1 and len(canonical) == 1607,
        "Cardinalité",
    )
    check(
        Counter(x["categorie"] for x in canonical)
        == {"CSB": 1093, "HC": 112, "HR": 31, "EPS": 28, "PMI": 112, "SALLE": 231},
        "Revue des effectifs requise",
    )
    check(
        sum(1 for d in dec if d["annuaire"] and d["annuaire"].startswith("WEB-HR"))
        == 36,
        "Annuaire régional incomplet",
    )
    for g, z in gov.items():
        z["effectifs"] = dict(
            Counter(x["categorie"] for x in canonical if x["code_gouv_sante"] == g)
        )
        z["effectifs"] = {
            k: z["effectifs"].get(k, 0)
            for k in ["CSB", "HC", "HR", "EPS", "PMI", "SALLE"]
        }
    with (ROOT / "infrastructure.csv").open(encoding="utf-8-sig", newline="") as f:
        grid = list(csv.reader(f, delimiter=";"))
    check(sha(ROOT / "infrastructure.csv") == meta["ins"]["sha256"], "Série modifiée")
    series = [
        {"annee": int(grid[6][i]), "categorie": k, "libelle": r[0], "nombre": int(r[i])}
        for i in range(1, 10)
        for k, r in zip(["HG", "IS", "HR", "HC", "CSB"], grid[7:], strict=True)
    ]
    attribution = "Ministère de la Santé de Tunisie · catalogue cc-by et nomenclatures publiques. Réutilisation indépendante. Sources par fiche et /v1/meta."
    limites = "Fiches documentaires. Activité, accès et soins non vérifiés. Ne pas utiliser pour une orientation médicale."
    meta["osm"].update(
        sha256=sha(ROOT / "points_osm.json"),
        traitement="109 objets OSM, nœuds ou points intérieurs. Liens indicatifs aux fiches.",
    )
    metadata = {
        "version": VERSION_DONNEES,
        "edition": DATE,
        "attribution": attribution,
        "limites": limites,
        "sources": meta,
        "references": refs,
        "perimetres": {
            "socle": 1264,
            "complement": 343,
            "tous": 1607,
            "unites": 2,
            "revue": 1,
        },
        "effectifs": dict(Counter(v["categorie"] for v in canonical)),
        "geographie": {
            "sites_osm": len(features),
            "licence": "ODbL 1.0",
            "attribution": "© contributeurs OpenStreetMap",
        },
        "avertissement": "Les noms, types et rapprochements sont harmonisés par le projet. Conserver les provenances. Aucune licence globale ne couvre toutes les sources.",
        "regles": "Une fiche est comptée une fois. EPS est un filtre juridique. CHU est un filtre de type. Les unités et les observations en revue sont séparées.",
    }
    out.mkdir(exist_ok=True, parents=True)
    if new_ids and len(ids) > nb_initial:
        # Un échec d'écriture doit laisser intact le registre précédent.
        with TemporaryDirectory(dir=ROOT) as tmp:
            candidate = Path(tmp) / frozen.name
            save(candidate, ids)
            candidate.replace(frozen)
    save(out / "clean_finess_tn.json", canonical)
    save(out / "unites.json", units)
    save(out / "revue.json", quarantine)
    save(
        out / "sites.geojson",
        {
            "type": "FeatureCollection",
            "attribution": "© contributeurs OpenStreetMap · ODbL 1.0",
            "source": meta["osm"],
            "limites": limites,
            "features": features,
        },
    )
    save(
        out / "statistiques.json",
        {"source": meta["ins"], "niveau": "Tunisie", "unite": "nombre", "data": series},
    )
    save(
        out / "gouvernorats.json",
        {"attribution": attribution, "data": list(gov.values())},
    )
    save(out / "meta.json", metadata)
    keys = [
        "tn_finess_id",
        "id",
        "reference",
        "perimetre",
        "nom_fr",
        "nom_ar",
        "categorie",
        "categorie_source",
        "facility_type",
        "care_level",
        "niveau_csb",
        "legal_status",
        "university_status",
        "statut",
        "code_gouv_sante",
        "gouvernorat",
        "delegation",
        "localite",
        "code_postal",
        "adresse",
        "code_source",
        "source",
        "date_ressource",
        "date_verification",
    ]
    csvout(
        out / "fiches.csv",
        [
            {k: r[k] for k in keys}
            | {
                "entite_juridique_id": (r["entite_juridique"] or {}).get("id"),
                "rangs": "|".join(map(str, r["rangs"])),
                "alertes": "|".join(r["alertes"]),
                "sources": " | ".join(r["sources"]),
                "producteur": "Ministère de la Santé · Tunisie / compilation indépendante",
            }
            for r in canonical
        ],
    )
    review = comparer(
        [x | xy.get(x["reference"], {}) for x in canonical + units + quarantine]
    )
    review.append(
        {
            "reference_a": "HC-0070",
            "reference_b": "HC-0097",
            "nom_a": archived["nom_fr"],
            "nom_b": index["HC-0097"]["nom_fr"],
            "score_nom": "",
            "distance_m": "",
            "score_confiance": "",
            "alertes": "homonymie_locale",
            "decision": "observation_isolee_non_fusionnee",
        }
    )
    for r in canonical:
        if r["alertes"]:
            review.append(
                {
                    "reference_a": r["reference"],
                    "reference_b": "",
                    "nom_a": r["nom_fr"],
                    "nom_b": "",
                    "score_nom": "",
                    "distance_m": "",
                    "score_confiance": "",
                    "alertes": "|".join(r["alertes"]),
                    "decision": "attribut_a_confirmer",
                }
            )
    csvout(out / "a_verifier.csv", review)
    files = [
        "clean_finess_tn.json",
        "revue.json",
        "unites.json",
        "sites.geojson",
        "statistiques.json",
        "gouvernorats.json",
        "meta.json",
        "fiches.csv",
        "a_verifier.csv",
    ]
    save(out / "empreintes.json", {k: sha(out / k) for k in files})
    save(
        BASE / "schema" / "finess.schema.json",
        TypeAdapter(list[Fiche]).json_schema()
        | {"$schema": "https://json-schema.org/draft/2020-12/schema"},
    )
    print(
        len(canonical),
        "fiches,",
        len(units),
        "unités,",
        len(features),
        "sites,",
        len(review),
        "contrôles",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--sortie", type=Path, default=BASE / "data")
    p.add_argument("--attribuer-nouveaux-ids", action="store_true")
    args = p.parse_args()
    build(args.sortie, args.attribuer_nouveaux_ids)
