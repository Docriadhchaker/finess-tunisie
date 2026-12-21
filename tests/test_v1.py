from pathlib import Path
from collections import Counter
import json, hashlib
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
import pytest
from api import app
from pipeline import build
from ingestion import importer
from ingestion import comparer, normaliser
from openpyxl import Workbook
from modeles import VERSION

root = Path(__file__).resolve().parents[1]


def js(f):
    return json.loads((root / f).read_text("utf8"))


client = TestClient(app)


def get(url):
    r = client.get(url)
    assert r.status_code == 200, (url, r.text[:380])
    return r.json()


def detail(k):
    return get("/etablissements/" + k)["data"]


def test_schemas():
    spec = get("/openapi.json")
    assert spec["info"]["version"] == VERSION and client.get("/docs").status_code == 200
    assert all(
        x in spec["paths"]
        for x in (
            "/etablissements",
            "/etablissements/{tn_finess_id}",
            "/etablissements/proximite",
            "/stats",
        )
    )
    sc = js("schema/finess.schema.json")
    Draft202012Validator.check_schema(sc)
    Draft202012Validator(sc).validate(js("data/clean_finess_tn.json"))


def test_registre():
    x = get("/stats")
    assert x["total"] == 1607 and x["par_categorie"] == dict(
        HC=112, HR=31, CSB=1093, EPS=28, SALLE=231, PMI=112
    )
    assert len(x["par_gouvernorat"]) == 24 and x["geolocalises"] == 109
    assert get("/v1/etablissements")["total"] == 1264
    assert get("/v1/etablissements?perimetre=tous")["total"] == 1607
    assert get("/etablissements?statut=actif")["total"] == 0
    assert get("/etablissements?statut=inconnu")["total"] == 1607
    assert get("/etablissements?care_level=2")["total"] == 31
    assert get("/stats?legal_status=EPA")["total"] == 2
    assert get("/stats?categorie=EPS")["total"] == 28
    assert get("/stats?categorie=CHU")["total"] == get("/stats")["par_type"]["CHU"]
    assert get("/stats?gouvernorat=أريانة") == get("/stats?gouvernorat=12")
    assert get("/etablissements?delegation=LA%20SOUKRA&code_postal=2036")["total"] >= 1
    assert get("/etablissements?q=شارل%20نيكول")["total"] == 1
    assert get("/etablissements?q=hopital%20charles%20nicolle")["total"] == 1
    assert get("/etablissements?niveau_csb=4")["total"] == 0


def test_pagination():
    vals = [
        x["tn_finess_id"]
        for n in range(1, 18)
        for x in get(f"/etablissements?page={n}&limite=100")["data"]
    ]
    assert len(set(vals)) == len(vals) == 1607
    assert get("/etablissements?page=99")["data"] == []
    assert len(get("/v1/exports/fiches.json")["data"]) == 1607
    assert (
        client.get("/v1/exports/fiches.csv").content
        == (root / "data/fiches.csv").read_bytes()
    )


def test_reconstruction(tmp_path):
    build(tmp_path)
    for name, h in js("data/empreintes.json").items():
        assert hashlib.sha256((tmp_path / name).read_bytes()).hexdigest() == h


def test_anciens_identifiants():
    original = js("sources/v1.json")
    allv = js("data/clean_finess_tn.json") + js("data/revue.json")
    mapping = {x["reference"]: x["id"] for x in allv}
    assert all(mapping[x["reference"]] == x["id"] for x in original)
    assert detail("HC-0070")["perimetre"] == "revue"
    assert detail("HC-0070")["id"] != detail("HC-0097")["id"]
    assert detail("tn-eps-54dceace177a2e3e")["reference"] == "EPS-0008"
    assert detail("EPS-0013")["alias"] and detail("EPS-0013")["source"] == "eps"


def test_decisions():
    d = js("sources/decisions.json")
    legacy = [x for x in d if (x["annuaire"] or "").startswith("WEB-HR-")]
    assert len({x["annuaire"] for x in legacy}) == 36
    assert Counter(x["categorie"] for x in legacy) == {"HR": 29, "EPS": 5, "UNITE": 2}
    assert (
        len({x["annuaire"] for x in d if (x["annuaire"] or "").startswith("WEB-EPS-")})
        == 22
    )
    assert {x["ligne_lf2026"] for x in d if x["categorie"] == "HR"} == set(
        range(186, 217)
    )
    for r in ["HC-0048", "HC-0060"]:
        x = detail(r)
        assert (
            x["categorie"] == "HR"
            and x["categorie_source"] == "HC"
            and x["care_level"] == 2
        )
    for u in get("/unites")["data"]:
        v = get("/etablissements/" + u["rattachement_id"])
        assert v["unites"] == [u]
    for r in [
        "WEB-HR-23-002",
        "WEB-HR-21-002",
        "WEB-HR-41-001",
        "WEB-HR-82-001",
        "WEB-HR-53-001",
        "JO-2024-234",
    ]:
        x = detail(r)
        assert x["categorie"] == "EPS"
        ej = x["entite_juridique"]
        assert ej["id"] != x["tn_finess_id"] and ej["convention_cnam"] is None
        assert get("/entites/" + ej["id"])["structures"] == [x["tn_finess_id"]]
    assert detail("WEB-EPS-11-009")["university_status"] is None
    assert detail("JO-2024-232")["legal_status"] == "EPA"
    assert get("/stats?categorie=HC&gouvernorat=33")["total"] == 7


def test_geo():
    geo = get("/v1/sites.geojson")["features"]
    assert len({x["id"] for x in geo}) == len(geo) == 109
    for f in geo:
        lon, lat = f["geometry"]["coordinates"]
        assert 7 < lon < 12 and 30 < lat < 38
    x = detail("EPS-0008")
    s = x["sites"][0]
    url = (
        f"/etablissements/proximite?lat={s['latitude']}&lon={s['longitude']}&rayon_km="
    )
    p = get(url + "1")
    assert (
        p["data"][0]["distance_km"] == 0
        and p["data"][0]["etablissement"]["id"] == x["id"]
    )
    ds = [x["distance_km"] for x in p["data"]]
    assert ds == sorted(ds) and max(ds) <= 1
    assert get(url + "0.001&categorie=CSB")["total"] == 0
    assert get("/v1/sites.geojson?id=HC-0070")["features"] == []
    assert get("/v1/sites.geojson?q=نيكول")["features"]
    assert client.get(url + "10").headers["cache-control"] == "no-store"


def test_ins():
    assert len(get("/v1/statistiques")["data"]) == 45
    assert [i["nombre"] for i in get("/v1/statistiques?annee=2024")["data"]] == [
        28,
        13,
        31,
        112,
        2104,
    ]
    assert (
        get("/v1/statistiques?annee=2024&categorie=CSB")["data"][0]["nombre"]
        != get("/stats?categorie=CSB")["total"]
    )


@pytest.mark.parametrize(
    "path",
    [
        "/etablissements?limite=101",
        "/etablissements?categorie=ZX",
        "/etablissements?statut=x",
        "/etablissements?q=",
        "/etablissements?gouvernorat=ZZ",
        "/stats?q=a&q=b",
        "/stats?test=1",
        "/etablissements/proximite?lat=290&lon=10&rayon_km=3",
        "/etablissements/proximite?lat=36&lon=10&rayon_km=-2",
        "/etablissements/proximite?lat=nan&lon=10&rayon_km=100",
    ],
)
def test_bad(path):
    assert client.get(path).status_code in (400, 422)


def test_http():
    r = client.get("/stats")
    assert client.head("/stats").content == b""
    assert (
        client.get("/stats", headers={"If-None-Match": r.headers["etag"]}).status_code
        == 304
    )
    assert client.post("/stats").status_code == 405
    assert client.get("/etablissements/aucun").status_code == 404
    assert client.get("/sources/v1.json").status_code == 404
    assert get("/healthz")["status"] == "ok"


def test_import(tmp_path):
    w = Workbook()
    s = w.active
    s.append(["nom_etab", "lib_structure", "Gouvernorat", "Délégation", "Code_Cnam"])
    s.append(["Centre de Santé de Base X", "CSB", "Béja", "Beja Nord", "0001"])
    w.save(tmp_path / "test.xlsx")
    a = importer(tmp_path / "test.xlsx")[0]
    assert a["reference"] == "0001"
    p = tmp_path / "test.csv"
    p.write_text(
        "Nom_FR;Categorie;Gouvernorat;Delegation\nCSB X;CSB;BEJA;Béja Nord\n",
        encoding="utf-8-sig",
    )
    b = importer(p)[0]
    assert comparer([a, b])[0]["score_nom"] == 100
    assert normaliser("Hôp. Circ. Test", True) == normaliser(
        "Hôpital de circonscription Test", True
    )
    assert normaliser("مَرْكَز الصِحَّة الأساسية سُكْرَة", True) == normaliser("سكرة", True)
    p = tmp_path / "osm.geojson"
    p.write_text(
        json.dumps(
            dict(
                type="FeatureCollection",
                features=[
                    dict(
                        type="Feature",
                        id="w/1",
                        geometry=dict(type="Point", coordinates=[10, 36]),
                        properties={"name:ar": "مركز"},
                    )
                ],
            )
        )
    )
    x = importer(p)[0]
    assert x["longitude"] == 10 and x["nom_ar"] == "مركز"
    other = x | dict(latitude=36.0005, nom_ar="تجربة", reference="2")
    assert comparer([x, other])[0]["distance_m"] < 100
    assert not comparer([x, other | dict(latitude=36.0012)])
    assert not comparer([a, b | dict(delegation="Autre")])
