"""Exporte un lot hors ligne pour le schéma PostgreSQL facultatif."""

import json
import sys
from pathlib import Path

from modeles import DATE

base = Path(__file__).resolve().parent


def read(n):
    return json.loads((base / "data" / n).read_text("utf8"))


def export():
    rows = read("clean_finess_tn.json") + read("unites.json") + read("revue.json")
    geo = read("sites.geojson")
    ins = read("statistiques.json")
    urls = {u for x in rows for u in x["sources"]}
    urls.add(ins["source"]["url"])
    urls.update(f["properties"]["lien"] for f in geo["features"])

    def source(url):
        prod, rights = "Ministère de la Santé · Tunisie", "voir conditions producteur"
        if "openstreetmap.org" in url:
            prod, rights = "© contributeurs OpenStreetMap", "ODbL 1.0"
        elif "ins.tn/" in url:
            prod, rights = "Ministère de la Santé via INS", "Conditions INS"
        elif "catalog.data.gov.tn" in url:
            rights = "cc-by"
        elif "finances.gov.tn" in url:
            prod = "Ministère des Finances"
        elif "jort.tn" in url:
            prod = "JORT · reproduction"
        elif "mehat.gov.tn" in url:
            prod = "Ministère de l’Équipement"
        elif "marchespublics.gov.tn" in url:
            prod = "HAICOP"
        return {"url": url, "producteur": prod, "droits": rights}

    return {
        "date": DATE,
        "fiches": rows,
        "geo": geo,
        "regions": read("gouvernorats.json")["data"],
        "ins": ins,
        "sources": [source(u) for u in sorted(urls)],
    }


if __name__ == "__main__":
    p = Path(sys.argv[1] if len(sys.argv) > 1 else "charger_lot.sql")
    text = json.dumps(export(), ensure_ascii=False, separators=(",", ":")).replace(
        "'", "''"
    )
    p.write_text(
        "SET standard_conforming_strings = on;\nCREATE TEMP TABLE lot(doc jsonb);\nINSERT INTO lot VALUES ('"
        + text
        + "'::jsonb);\n"
        + (base / "schema" / "charger.sql").read_text("utf8"),
        encoding="utf8",
    )
