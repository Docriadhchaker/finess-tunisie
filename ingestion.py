"""Importer des fichiers locaux CSV, Excel, JSON et GeoJSON, ou réexaminer les sources publiques.
Un enregistrement externe ne peut modifier le registre sans décision explicite.
"""

import argparse
import hashlib
import io
import itertools
import json
import re
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

import pandas as pd
from geopy.distance import geodesic
from shapely.geometry import shape
from thefuzz import fuzz


def normaliser(x, nom=False):
    s = unicodedata.normalize("NFKD", str(x or "").casefold())
    s = "".join(c for c in s if not unicodedata.combining(c) and c != "ـ").translate(
        str.maketrans({"ى": "ي", "ؤ": "و", "ئ": "ي", "ڨ": "ق", "œ": "oe"})
    )
    s = " ".join(re.sub(r"[_\W]+", " ", s).split())
    if nom:
        s = re.sub(
            r"^(?:centre (?:de soins )?de sante de base|c s b|csb|dispensaire|مركز (?:الرعاية )?الصح(?:ة|ية) الاساسية|مستوصف|h(?:op(?:ital)?)? (?:de )?circ(?:onscription)?|hopital regional|hopital universitaire|hopital|chu|hc|hr|المستشفي الجهوي|المستشفي المحلي|مستشفي|المستشفي)\b\s*",
            "",
            s,
        )
        s = re.sub(r"^(?:de|du|des|d)\s+", "", s)
    return s.strip()


def cle(x):
    return normaliser(x).replace(" ", "")


COLS = {
    "nom_fr": [
        "Nom_FR",
        "nom_etab",
        "name:fr",
        "lib_etab",
        "lib_hop",
        "nom",
        "name",
        "raison_sociale",
        "structure",
        "etablissement",
        "label",
        "اسم المؤسسة",
    ],
    "nom_ar": ["Nom_AR", "name:ar", "nom_arabe", "الاسم", "اسم الهيكل"],
    "gouvernorat": ["gouvernorat", "region", "lib_gouv", "gov", "ولاية", "الولاية"],
    "code_gouv_sante": ["code_gouv_sante", "cod_gouv"],
    "delegation": ["delegation", "المعتمدية", "معتمدية"],
    "categorie": [
        "categorie",
        "lib_structure",
        "type_etab",
        "type",
        "amenity",
        "healthcare",
        "الصنف",
    ],
    "adresse": ["adresse", "address", "addr:street", "العنوان"],
    "code_postal": ["code_postal", "cod_postal", "addr:postcode"],
    "latitude": ["lat", "latitude", "y_wgs84"],
    "longitude": ["longitude", "long", "lng", "lon", "x_wgs84"],
    "source_url": ["source_url", "url", "source"],
    "reference": [
        "reference",
        "ref",
        "id",
        "code_etablissement",
        "code_cnam",
        "osm_id",
        "identifiant",
    ],
}
types = {
    "centre de soins de sante de base": "CSB",
    "centre de sante de base": "CSB",
    "مركز الصحة الاساسية": "CSB",
    "salle de soins": "SALLE",
    "centre de protection maternelle et infantile": "PMI",
    "hopital de circonscription": "HC",
    "hopital regional": "HR",
    "hop circ": "HC",
    "hospital": "HOPITAL",
    "clinic": "CLINIQUE",
}


def records(path):
    path = Path(path)
    ext = path.suffix.lower()
    if ext in (".xlsx", ".xls"):
        for sheet, df in pd.read_excel(
            path, sheet_name=None, dtype=str, keep_default_na=False
        ).items():
            for r in df.fillna("").to_dict("records"):
                yield sheet, r
    elif ext in (".geojson", ".json"):
        obj = json.loads(path.read_text("utf-8-sig"))
        if isinstance(obj, dict) and obj.get("type") == "FeatureCollection":
            for f in obj["features"]:
                r = dict(f.get("properties") or {})
                if f.get("id") is not None:
                    r.setdefault("id", f["id"])
                if f.get("geometry"):
                    geom = shape(f["geometry"])
                    if (
                        not geom.is_empty
                        and geom.is_valid
                        and geom.geom_type in ("Point", "Polygon", "MultiPolygon")
                    ):
                        pt = geom.representative_point()
                        r.update(latitude=pt.y, longitude=pt.x)
                yield "", r
        else:
            if isinstance(obj, dict):
                obj = obj.get("data", obj.get("result", {}).get("records", []))
            if not isinstance(obj, list) or not obj:
                raise ValueError("Liste JSON absente")
            for r in obj:
                yield "", r
    else:
        raw = path.read_bytes()
        try:
            txt = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            txt = raw.decode("cp1252")
        first = txt.splitlines()[0]
        sep = max([",", ";", "\t", "|"], key=first.count)
        df = pd.read_csv(io.StringIO(txt), sep=sep, dtype=str, keep_default_na=False)
        for r in df.to_dict("records"):
            yield "", r


def point(r):
    try:
        a, b = [float(str(r[k]).replace(",", ".")) for k in ("latitude", "longitude")]
        return (a, b) if 30 <= a <= 38 and 7 <= b <= 12 else None
    except (ValueError, KeyError, TypeError):
        return None


def importer(path, source_url="", defaults=None):
    result = []
    terr = Path(__file__).resolve().parent / "sources" / "territoires.json"
    govmap = {
        cle(t[n]): t["code_gouv_sante"]
        for t in json.loads(terr.read_text("utf8"))
        for n in ("nom_fr", "nom_ar")
    }
    govmap.update(kef="33", mannouba="14", mednine="82", seliana="34", karaouan="41")
    for idx, (sheet, raw) in enumerate(records(path), 1):
        row = {cle(k): str(v).strip() for k, v in raw.items() if v is not None}
        r = {
            k: next((row[cle(c)] for c in variants if row.get(cle(c))), "")
            for k, variants in COLS.items()
        }
        for k, v in (defaults or {}).items():
            if not r.get(k):
                r[k] = v
        if r["code_gouv_sante"] == "":
            r["code_gouv_sante"] = govmap.get(cle(r["gouvernorat"]), "")
        if (
            not r["nom_ar"]
            and re.search("[ء-ي]", r["nom_fr"])
            and not re.search("[a-zA-Z]", r["nom_fr"])
        ):
            r["nom_ar"], r["nom_fr"] = r["nom_fr"], ""
        if not (r["nom_fr"] or r["nom_ar"]):
            raise ValueError(f"Nom manquant {path} ligne {idx}")
        r["categorie"] = types.get(normaliser(r["categorie"]), r["categorie"].upper())
        r["source_url"] = source_url or r["source_url"] or Path(path).name
        r["reference"] = r["reference"] or f"{Path(path).name}:{sheet}:{idx}"
        pt = point(r)
        r["alerte_gps"] = (
            "coordonnees_invalides"
            if not pt and (r["latitude"] or r["longitude"])
            else ""
        )
        r["latitude"], r["longitude"] = pt or (None, None)
        r.update(fichier=Path(path).name, feuille=sheet, rang=idx)
        result.append(r)
    return result


def comparer(rows):
    """Deux seuils stricts. Un gouvernorat différent ne supprime jamais une alerte GPS."""
    codes = {
        cle(v["gouvernorat"]): v["code_gouv_sante"]
        for v in rows
        if v.get("code_gouv_sante") and v.get("gouvernorat")
    }
    codes.update(kef="33", seliana="34", mannouba="14", mednine="82", karaouan="41")
    terr = defaultdict(list)
    gps = []
    pairs = set()
    points = {}
    names = []
    gov = []
    deleg = []
    for i, v in enumerate(rows):
        g = cle(v.get("gouvernorat"))
        g = v.get("code_gouv_sante") or codes.get(g, g)
        d = cle(v.get("delegation"))
        gov.append(g)
        deleg.append(d)
        if g:
            terr[g].append(i)
        pt = point(v)
        if pt:
            points[i] = pt
            gps.append(i)
        names.append([normaliser(v.get(k), True) for k in ("nom_fr", "nom_ar")])
    for group in terr.values():
        for i, j in itertools.combinations(group, 2):
            if not deleg[i] or not deleg[j] or deleg[i] == deleg[j]:
                pairs.add((i, j))
    for i, j in itertools.combinations(gps, 2):
        a, b = points[i]
        c, d = points[j]
        if abs(a - c) < 0.001 and abs(b - d) < 0.0013:
            pairs.add((i, j))
    results = []
    for i, j in sorted(pairs):
        same = bool(
            gov[i]
            and gov[i] == gov[j]
            and (not deleg[i] or not deleg[j] or deleg[i] == deleg[j])
        )
        score = max(
            (
                fuzz.ratio(a, b)
                for a, b in zip(names[i], names[j], strict=False)
                if a and b
            ),
            default=0,
        )
        m = (
            geodesic(points[i], points[j]).meters
            if i in points and j in points
            else None
        )
        if not ((same and score > 85) or (m is not None and m < 100)):
            continue
        v, w = rows[i], rows[j]
        alerts = []
        if not same:
            alerts.append("territoires_incomplets_ou_divergents")
        elif not (deleg[i] and deleg[j]):
            alerts.append("gouvernorat_seul")
        if v.get("categorie") != w.get("categorie"):
            alerts.append("types_distincts")
        if m is not None and m >= 100:
            alerts.append("ecart_geo")
        if m is not None and m < 100 and score <= 85:
            alerts.append("coimplantation_possible")
        sc = round(
            0.65 * score
            + (0.2 * max(0, 100 - m) if m is not None else 0)
            + 10 * same
            + 5 * bool(deleg[i] and deleg[i] == deleg[j])
        )
        results.append(
            {
                "reference_a": v["reference"],
                "reference_b": w["reference"],
                "nom_a": v.get("nom_fr") or v.get("nom_ar"),
                "nom_b": w.get("nom_fr") or w.get("nom_ar"),
                "score_nom": score,
                "distance_m": round(m, 3) if m is not None else "",
                "score_confiance": sc,
                "alertes": "|".join(alerts),
                "decision": "a_verifier",
            }
        )
    return results


def verifier_sources(dest, urls):
    """Télécharge dans un espace de revue distinct. Ne modifie jamais un instantané."""
    import requests

    dest = Path(dest)
    dest.mkdir(exist_ok=False, parents=True)
    logs = []
    for n, url in enumerate(dict.fromkeys(urls), 1):
        try:
            response = requests.get(
                url,
                timeout=(8, 40),
                headers={"User-Agent": "Finess-TN-source-review/1.1"},
            )
            response.raise_for_status()
            b = response.content
            name = f"{n:04d}.bin"
            (dest / name).write_bytes(b)
            logs.append(
                {
                    "url": url,
                    "fichier": name,
                    "sha256": hashlib.sha256(b).hexdigest(),
                    "statut": response.status_code,
                }
            )
        except requests.RequestException as e:
            logs.append({"url": url, "erreur": str(e)})
        time.sleep(0.35)
    (dest / "collecte.json").write_text(
        json.dumps(logs, ensure_ascii=False, indent=2), "utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Import de candidats. Aucune promotion automatique d’une nouvelle source."
    )
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--sortie", type=Path, required=True)
    parser.add_argument("--collecte", action="store_true")
    args = parser.parse_args()
    if args.collecte:
        folder = Path(__file__).resolve().parent / "sources"
        urls = [
            v["fichier"]
            for k, v in json.loads((folder / "sources.json").read_text("utf8")).items()
            if k in ("hc", "eps", "csb")
        ]
        urls.append("https://www.ins.tn/statistiques/122")
        urls.extend(
            u
            for d in json.loads((folder / "decisions.json").read_text("utf8"))
            for u in d["sources"]
            if "sante" in u
        )
        verifier_sources(args.sortie, urls)
    else:
        if not args.files:
            parser.error("Au moins un fichier requis")
        imported = [r for p in args.files for r in importer(p)]
        args.sortie.mkdir(exist_ok=False, parents=True)
        (args.sortie / "candidats.json").write_text(
            json.dumps(imported, ensure_ascii=False, indent=2), "utf8"
        )
        canonical = json.loads(
            (
                Path(__file__).resolve().parent / "data" / "clean_finess_tn.json"
            ).read_text("utf8")
        )
        points = json.loads(
            (Path(__file__).resolve().parent / "data" / "sites.geojson").read_text(
                "utf8"
            )
        )["features"]
        bysite = {
            f["properties"]["tn_finess_id"]: f["geometry"]["coordinates"]
            for f in points
        }
        for old in canonical:
            if old["tn_finess_id"] in bysite:
                old["longitude"], old["latitude"] = bysite[old["tn_finess_id"]]
        for r in imported:
            r["reference"] = (
                f"IMPORT:{r['fichier']}:{r['feuille']}:{r['rang']}:{r['reference']}"
            )
        pairs = [
            r
            for r in comparer(canonical + imported)
            if r["reference_b"].startswith("IMPORT:")
        ]
        matched = {r[k] for r in pairs for k in ["reference_a", "reference_b"]}
        for r in imported:
            if r["reference"] not in matched:
                pairs.append(
                    {
                        "reference_a": r["reference"],
                        "reference_b": "",
                        "nom_a": r["nom_fr"] or r["nom_ar"],
                        "nom_b": "",
                        "score_nom": "",
                        "distance_m": "",
                        "score_confiance": "",
                        "alertes": r["alerte_gps"] or "nouvelle_observation",
                        "decision": "a_verifier",
                    }
                )
        df = pd.DataFrame(
            pairs,
            columns=[
                "reference_a",
                "reference_b",
                "nom_a",
                "nom_b",
                "score_nom",
                "distance_m",
                "score_confiance",
                "alertes",
                "decision",
            ],
        )
        df.map(
            lambda x: (
                "'" + x
                if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@"))
                else x
            )
        ).to_csv(
            args.sortie / "a_verifier.csv", index=False, sep=";", encoding="utf-8-sig"
        )
