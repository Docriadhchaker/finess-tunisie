import asyncio
import hashlib
import json
from collections import Counter
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from jsonschema import Draft202012Validator
from openpyxl import Workbook
from pydantic import TypeAdapter, ValidationError

from api import ExportFiches, app
from ingestion import comparer, importer, normaliser
from modeles import VERSION, VERSION_DONNEES, Assertion, Fiche, PersonneMorale
from pipeline import build

root = Path(__file__).resolve().parents[1]


def js(f):
    return json.loads((root / f).read_text("utf8"))


def request(url, *, method="GET", **kwargs):
    async def send():
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
            follow_redirects=True,
        ) as client:
            return await client.request(method, url, **kwargs)

    return asyncio.run(send())


def get(url):
    r = request(url)
    assert r.status_code == 200, (url, r.text[:380])
    return r.json()


def detail(k):
    return get("/etablissements/" + k)["data"]


def test_schemas():
    spec = get("/openapi.json")
    assert spec == js("openapi.json")
    for route, model in [("/unites", "Unites"), ("/entites/{ej_id}", "Entite")]:
        response = spec["paths"][route]["get"]["responses"]["200"]
        assert response["content"]["application/json"]["schema"]["$ref"] == (
            "#/components/schemas/" + model
        )
    assert spec["info"]["version"] == VERSION and request("/docs").status_code == 200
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


def test_versions_independantes():
    r = request("/healthz")
    assert r.json() == {"status": "ok", "version": VERSION, "fiches": 1607}
    assert r.headers["X-API-Version"] == VERSION
    meta = request("/v1/meta")
    assert meta.json() == js("data/meta.json")
    assert meta.json()["version"] == VERSION_DONNEES
    assert meta.headers["X-API-Version"] == VERSION


def test_contrat_reponses_et_erreurs():
    spec = get("/openapi.json")
    formats = {
        "/v1/exports/fiches.csv": "text/csv",
        "/v1/sites.geojson": "application/geo+json",
    }
    for route, operations in spec["paths"].items():
        reponses = operations["get"]["responses"]
        contenu = reponses["200"]["content"]
        media = formats.get(route, "application/json")
        assert set(contenu) == {media}
        assert contenu[media]["schema"]
        for code in ("400", "414", "422"):
            assert reponses[code]["content"]["application/json"]["schema"]
        if "{" in route or route == "/v1/sites.geojson":
            assert reponses["404"]["content"]["application/json"]["schema"]
        assert ("304" in reponses) == (route != "/healthz" and "proximite" not in route)

    # Les schémas déclarés doivent aussi décrire les documents réellement servis.
    for route, fichier in [
        ("/v1/gouvernorats", "gouvernorats.json"),
        ("/v1/statistiques", "statistiques.json"),
        ("/v1/sites.geojson", "sites.geojson"),
    ]:
        r = request(route)
        assert r.headers["content-type"] == formats.get(route, "application/json")
        assert r.json() == js(f"data/{fichier}")
    ExportFiches.model_validate_json(request("/v1/exports/fiches.json").content)


def test_filtres_explicites():
    assert len(get("/v1/statistiques?annee=2018")["data"]) == 5
    assert len(get("/v1/sites.geojson")["features"]) == 109
    assert request("/v1/sites.geojson?id=absent").status_code == 404
    assert request("/entites/absente").status_code == 404
    assert request("/stats?q=" + "a" * 2048).status_code == 414
    for route in get("/openapi.json")["paths"]:
        path = route.replace("{tn_finess_id}", "HC-0060").replace("{ej_id}", "absente")
        params = {"inattendu": "1"}
        if path.endswith("/proximite"):
            params.update(lat="36", lon="10", rayon_km="5")
        response = request(path, params=params)
        assert response.status_code == 422, path
        assert response.json()["detail"][0]["loc"] == ["query", "inattendu"]


def test_parite_schema_fiches():
    attendu = TypeAdapter(list[Fiche]).json_schema()
    attendu["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    assert js("schema/finess.schema.json") == attendu


@pytest.mark.parametrize(
    "model,champ,debut,fin",
    [
        (PersonneMorale, "entite_juridique", "debut", "fin"),
        (Assertion, "historique", "debut_effet", "fin_effet"),
    ],
)
def test_dates(model, champ, debut, fin):
    obj = detail("EPS-0008")[champ]
    if champ == "historique":
        obj = obj[0]
    for d, f in [
        (None, "2024-01-01"),
        ("2024-01-01", None),
        ("2024-01-01", "2024-01-01"),
    ]:
        model.model_validate(obj | {debut: d, fin: f})
    with pytest.raises(ValidationError, match=fin):
        model.model_validate(obj | {debut: "2024-01-02", fin: "2024-01-01"})


def test_liens_et_categories():
    hc = detail("HC-0097")
    for changements, motif in [
        ({"perimetre": "unite"}, "perimetre=unite"),
        ({"facility_type": "UNITE"}, "facility_type=UNITE"),
        (
            {"rattachement_id": get("/unites")["data"][0]["tn_finess_id"]},
            "rattachement_id",
        ),
        ({"categorie": "PMI"}, "perimetre=complement"),
        ({"categorie": "SALLE"}, "perimetre=complement"),
        ({"categorie": "CSB"}, "facility_type=CSB"),
        ({"facility_type": "CSB"}, "categorie=CSB"),
        ({"niveau_csb": 1}, "niveau_csb"),
    ]:
        with pytest.raises(ValidationError, match=motif):
            Fiche.model_validate(hc | changements)


def test_uuid_version_et_variante():
    fiche = detail("HC-0097")
    prefixe, suffixe = fiche["tn_finess_id"].rsplit("-", 1)
    for index, valeur in [(12, "1"), (16, "7")]:
        cle = prefixe + "-" + suffixe[:index] + valeur + suffixe[index + 1 :]
        with pytest.raises(ValidationError, match="tn_finess_id"):
            Fiche.model_validate(fiche | {"tn_finess_id": cle})


@pytest.mark.parametrize(
    "nom,code",
    [
        ("El Kef", "33"),
        ("LE-KEF", "33"),
        ("La Manouba", "14"),
        ("La Mannouba", "14"),
        ("L’Ariana", "12"),
        ("Séliana", "34"),
        ("Karaouan", "41"),
        ("Médenine", "82"),
        ("Mednine", "82"),
        ("أريانة", "12"),
        ("إريانه", "12"),
        ("آريانة", "12"),
        ("اريانه", "12"),
        ("منوبه", "14"),
        ("سُوسَه", "51"),
    ],
)
def test_variantes_gouvernorat(nom, code, tmp_path):
    assert get("/stats?gouvernorat=" + nom) == get("/stats?gouvernorat=" + code)
    fichier = tmp_path / "test.csv"
    fichier.write_text(f"Nom_FR;Gouvernorat\nCSB Test;{nom}\n", encoding="utf-8-sig")
    assert importer(fichier)[0]["code_gouv_sante"] == code


@pytest.mark.parametrize(
    "reference, variante", [("CSB-0544", "El Kef"), ("CSB-0958", "La Manouba")]
)
def test_rapprochement_territorial(reference, variante):
    fiche = detail(reference)
    candidat = fiche | {
        "reference": "test",
        "code_gouv_sante": "",
        "gouvernorat": variante,
    }
    assert comparer([fiche, candidat])[0]["score_nom"] == 100
    inconnu = candidat | {"gouvernorat": "Atlantide"}
    assert comparer([inconnu, inconnu | {"reference": "autre"}]) == []


@pytest.mark.parametrize("q", ["   ", " …?! ", "،؛؟"])
def test_geo_filtre_vide(q):
    r = request("/v1/sites.geojson", params={"q": q})
    assert r.status_code == 400 and r.json() == {"detail": "Filtre vide"}


def test_exports_sans_disque_ni_sites(monkeypatch):
    attendu = js("data/clean_finess_tn.json")
    csv = (root / "data/fiches.csv").read_bytes()
    assert detail("EPS-0008")["sites"]

    def interdit(*args, **kwargs):
        pytest.fail("Lecture d’un fichier pendant un export")

    monkeypatch.setattr(Path, "open", interdit)
    export = get("/v1/exports/fiches.json")
    assert export["data"] == attendu
    assert all(not r["sites"] for r in export["data"])
    r = request("/v1/exports/fiches.csv")
    assert r.headers["content-type"] == "text/csv; charset=utf-8"
    assert r.content == csv


def test_registre():
    x = get("/stats")
    assert x["total"] == 1607 and x["par_categorie"] == {
        "HC": 112,
        "HR": 31,
        "CSB": 1093,
        "EPS": 28,
        "SALLE": 231,
        "PMI": 112,
    }
    assert len(x["par_gouvernorat"]) == 24 and x["geolocalises"] == 109
    assert get("/v1/etablissements")["total"] == 1264
    assert get("/v1/etablissements?perimetre=tous")["total"] == 1607
    assert get("/v1/stats")["perimetre"] == "tous"
    assert get("/v1/stats?perimetre=socle")["total"] == 1264
    assert get("/v1/etablissements?categorie=PMI")["perimetre"] == "complement"
    assert get("/stats?categorie=chu")["total"] == get("/stats?categorie=CHU")["total"]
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
        request("/v1/exports/fiches.csv").content
        == (root / "data/fiches.csv").read_bytes()
    )


def test_reconstruction(tmp_path, monkeypatch):
    # Le pipeline écrit aussi le schéma sous BASE, indépendamment du lot de sortie.
    monkeypatch.setattr("pipeline.BASE", tmp_path)
    (tmp_path / "schema").mkdir()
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
        assert detail(u["reference"]) == u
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
    assert request(url + "10").headers["cache-control"] == "no-store"


def test_ins():
    limite = max(r["annee"] for r in js("data/statistiques.json")["data"])
    assert get(f"/v1/statistiques?annee={limite}")["data"]
    assert request(f"/v1/statistiques?annee={limite + 1}").status_code == 422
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
    "path, statut",
    [
        ("/etablissements?limite=101", 422),
        ("/etablissements?categorie=ZX", 400),
        ("/etablissements?categorie=UNITE", 400),
        ("/etablissements?care_level=4", 422),
        ("/etablissements?niveau_csb=5", 422),
        ("/etablissements?statut=x", 422),
        ("/etablissements?q=", 422),
        ("/etablissements?gouvernorat=ZZ", 400),
        ("/stats?q=a&q=b", 400),
        ("/stats?test=1", 422),
        ("/v1/statistiques?anne=2018", 422),
        ("/v1/sites.geojson?id=", 422),
        ("/v1/sites.geojson?id=%20", 422),
        ("/v1/sites.geojson?ids=HC-0060", 422),
        ("/etablissements/proximite?lat=290&lon=10&rayon_km=3", 422),
        ("/etablissements/proximite?lat=36&lon=10&rayon_km=-2", 422),
        ("/etablissements/proximite?lat=nan&lon=10&rayon_km=100", 422),
    ],
)
def test_bad(path, statut):
    assert request(path).status_code == statut


def test_http():
    r = request("/stats")
    assert request("/stats", method="HEAD").content == b""
    assert (
        request("/stats", headers={"If-None-Match": r.headers["etag"]}).status_code
        == 304
    )
    assert request("/stats", method="POST").status_code == 405
    assert request("/etablissements/aucun").status_code == 404
    assert request("/sources/v1.json").status_code == 404
    assert get("/healthz")["status"] == "ok"


def test_etag_ordre_des_filtres():
    tag = request("/stats?categorie=HR&gouvernorat=21").headers["etag"]
    headers = {"If-None-Match": tag}
    assert (
        request("/stats?gouvernorat=21&categorie=HR", headers=headers).status_code
        == 304
    )
    assert (
        request("/stats?gouvernorat=21&categorie=HC", headers=headers).status_code
        == 200
    )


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
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "id": "w/1",
                        "geometry": {"type": "Point", "coordinates": [10, 36]},
                        "properties": {"name:ar": "مركز"},
                    }
                ],
            }
        )
    )
    x = importer(p)[0]
    assert x["longitude"] == 10 and x["nom_ar"] == "مركز"
    other = x | {"latitude": 36.0005, "nom_ar": "تجربة", "reference": "2"}
    assert comparer([x, other])[0]["distance_m"] < 100
    assert not comparer([x, other | {"latitude": 36.0012}])
    assert not comparer([a, b | {"delegation": "Autre"}])
