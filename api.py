"""API de lecture. L'API ne requiert ni base de données ni collecte réseau."""

import hashlib
import json
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Annotated, Literal, get_args
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse, Response
from geopy.distance import geodesic
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, TypeAdapter

from modeles import (
    DATE,
    VERSION,
    CareLevel,
    Categorie,
    Fiche,
    Id,
    Legal,
    NiveauCSB,
    PersonneMorale,
    Site,
    Statut,
    TypeStructure,
)

ROOT = Path(__file__).resolve().parent / "data"
CATEGORIES = (set(get_args(Categorie)) | set(get_args(TypeStructure))) - {"UNITE"}
empreintes = (ROOT / "empreintes.json").read_bytes()
bruts = {}
for name, signature in json.loads(empreintes).items():
    bruts[name] = (ROOT / name).read_bytes()
    if hashlib.sha256(bruts[name]).hexdigest() != signature:
        raise RuntimeError("Intégrité du lot : " + name)
meta = json.loads(bruts["meta.json"])
if meta["version"] != VERSION or meta["edition"] != DATE:
    raise RuntimeError("Version ou date du lot incompatible avec le contrat")
regions = json.loads(bruts["gouvernorats.json"])
series = json.loads(bruts["statistiques.json"])
geo = json.loads(bruts["sites.geojson"])
fiches = json.loads(bruts["clean_finess_tn.json"])
units = json.loads(bruts["unites.json"])
revue = json.loads(bruts["revue.json"])

# Figer les réponses documentaires avant l'ajout des sites OSM en mémoire.
EXPORT_CSV = bruts["fiches.csv"]
EXPORT_JSON = JSONResponse(
    {
        "attribution": meta["attribution"],
        "limites": meta["limites"],
        "sources": meta["sources"],
        "data": fiches,
    }
).body
del bruts

directory = fiches + units + revue
by_id = {i: x for x in directory for i in (x["tn_finess_id"], x["id"], x["reference"])}
entities = {
    x["entite_juridique"]["id"]: x["entite_juridique"]
    for x in fiches
    if x["entite_juridique"]
}
for f in geo["features"]:
    v = f["properties"]
    lon, lat = f["geometry"]["coordinates"]
    site = Site(
        id=v["site_id"],
        longitude=lon,
        latitude=lat,
        osm=f["id"],
        nom_osm=v["nom_osm"],
        nom_ar_osm=v["nom_ar_osm"],
        date_objet=v["date_objet"],
        methode=v["methode"],
        source_url=v["lien"],
    )
    by_id[v["tn_finess_id"]]["sites"].append(site.model_dump(mode="json"))
for r in directory:
    Fiche.model_validate(r)
places = [(r, s) for r in fiches for s in r["sites"]]
if (
    len(places) != meta["geographie"]["sites_osm"]
    or len(fiches) != meta["perimetres"]["tous"]
):
    raise RuntimeError("Instantané incomplet")


ARABE = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ـ": None})


def fold(v):
    t = unicodedata.normalize("NFKD", str(v or "").translate(ARABE)).casefold()
    return " ".join(
        re.sub(
            r"[_\W]+", " ", "".join(c for c in t if not unicodedata.combining(c))
        ).split()
    )


def code(s):
    return fold(s).replace(" ", "")


def termes(q):
    mots = fold(q).split()
    if q is not None and not mots:
        raise HTTPException(400, "Filtre vide")
    return mots


govs = {
    code(v[k]): v["code_gouv_sante"]
    for v in regions["data"]
    for k in ["code_gouv_sante", "nom_fr", "nom_ar"]
}
govs.update(
    lariana="12",
    mannouba="14",
    lamanouba="14",
    lamannouba="14",
    kef="33",
    elkef="33",
    seliana="34",
    karaouan="41",
    mednine="82",
)
search = {
    x["tn_finess_id"]: fold(
        " ".join(
            [
                str(x[k] or "")
                for k in [
                    "nom_fr",
                    "nom_ar",
                    "adresse",
                    "localite",
                    "code_postal",
                    "delegation",
                    "gouvernorat",
                    "id",
                    "reference",
                    "code_source",
                    "tn_finess_id",
                ]
            ]
            + x["alias"]
        )
    )
    for x in fiches
}


# Les paramètres HTTP arrivent sous forme de texte, même pour un Literal entier.
entier = BeforeValidator(TypeAdapter(int).validate_python)


class Params(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    gouvernorat: str | None = Field(
        None, min_length=1, max_length=55, description="Nom FR, AR ou code santé"
    )
    delegation: str | None = Field(None, min_length=1, max_length=90)
    categorie: str | None = Field(
        None,
        min_length=2,
        max_length=25,
        description="CSB, HC, HR, EPS, PMI, SALLE ou type structurel, par exemple CHU",
    )
    statut: Statut | None = None
    perimetre: Literal["socle", "complement", "tous"] | None = None
    code_postal: str | None = Field(None, pattern="^[0-9]{4}$")
    q: str | None = Field(None, min_length=1, max_length=100)
    niveau_csb: Annotated[NiveauCSB, entier] | None = None
    care_level: Annotated[CareLevel, entier] | None = None
    legal_status: Legal | None = None
    avec_gps: bool | None = None


class Page(Params):
    page: int = Field(1, ge=1, le=10000)
    limite: int = Field(25, ge=1, le=100)


class Nearby(Params):
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lon: float = Field(ge=-180, le=180, allow_inf_nan=False)
    rayon_km: float = Field(gt=0, le=500, allow_inf_nan=False)


class Liste(BaseModel):
    total: int
    page: int
    pages: int
    limite: int
    perimetre: str
    attribution: str
    limites: str
    data: list[Fiche]


class Detail(BaseModel):
    attribution: str
    limites: str
    data: Fiche
    unites: list[Fiche]


class Entite(BaseModel):
    attribution: str
    limites: str
    data: PersonneMorale
    structures: list[Id]


class Unites(BaseModel):
    attribution: str
    limites: str
    data: list[Fiche]


class Distance(BaseModel):
    distance_km: float
    etablissement: Fiche
    site: Site


class Proximite(BaseModel):
    total: int
    sites_examines: int
    limites: str
    attribution: str
    data: list[Distance]


class Stats(BaseModel):
    perimetre: str
    total: int
    par_categorie: dict[str, int]
    par_gouvernorat: dict[str, dict[str, int]]
    par_type: dict[str, int]
    geolocalises: int
    attribution: str
    limites: str


app = FastAPI(
    title="FINESS Tunisie · référentiel indépendant",
    version=VERSION,
    redoc_url=None,
    description="Catalogue documentaire non officiel. Le statut inconnu ne signifie ni fermé ni ouvert. Les distances concernent une sélection incomplète de sites, sans orientation de soins. Les noms et les dates des sources figurent dans /v1/meta.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "HEAD"],
    allow_headers=["If-None-Match"],
    expose_headers=["ETag", "X-API-Version"],
)


@app.middleware("http")
async def limits(request: Request, call_next):
    if len(request.scope["query_string"]) > 2048:
        return JSONResponse({"detail": "Requête trop longue"}, 414)
    if len(request.query_params.multi_items()) != len(request.query_params):
        return JSONResponse({"detail": "Paramètre répété"}, 400)
    if request.method == "HEAD":
        request.scope["method"] = "GET"
        head = True
    else:
        head = False
    response = await call_next(request)
    response.headers["X-API-Version"] = VERSION
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    cache = (
        response.status_code == 200
        and request.url.path not in ("/healthz", "/docs")
        and "proximite" not in request.url.path
    )
    response.headers["Cache-Control"] = (
        "public, max-age=300, must-revalidate" if cache else "no-store"
    )
    if cache:
        params = urlencode(sorted(request.query_params.items()))
        tag = (
            '"'
            + hashlib.sha256(
                (EDITION + request.url.path + "?" + params).encode()
            ).hexdigest()
            + '"'
        )
        response.headers["ETag"] = tag
        if any(
            t.strip().removeprefix("W/") in (tag, "*")
            for t in request.headers.get("if-none-match", "").split(",")
        ):
            return Response(
                status_code=304,
                headers={
                    k: v
                    for k, v in response.headers.items()
                    if k not in ("content-length", "content-type")
                },
            )
    return (
        Response(status_code=response.status_code, headers=dict(response.headers))
        if head
        else response
    )


EDITION = hashlib.sha256(VERSION.encode() + b"\0" + empreintes).hexdigest()
credits = {
    "attribution": meta["attribution"]
    + " Sites © contributeurs OpenStreetMap, ODbL 1.0, /v1/sites.geojson.",
    "limites": meta["limites"],
}


def lookup(key):
    if key not in by_id:
        raise HTTPException(404, "Identifiant inconnu")
    return by_id[key]


def query(p, legacy=False):
    cat = p.categorie.upper() if p.categorie else None
    if cat and cat not in CATEGORIES:
        raise HTTPException(400, "Catégorie inconnue")
    extra = cat in ("SALLE", "PMI")
    scope = p.perimetre or ("complement" if extra else "socle" if legacy else "tous")
    if cat and scope != "tous" and extra != (scope == "complement"):
        raise HTTPException(400, "Périmètre incompatible")
    g = govs.get(code(p.gouvernorat))
    d = code(p.delegation)
    if p.gouvernorat and not g:
        raise HTTPException(400, "Gouvernorat inconnu")
    words = termes(p.q)
    if p.delegation and not d:
        raise HTTPException(400, "Filtre vide")
    result = []
    for x in fiches:
        if scope != "tous" and x["perimetre"] != scope:
            continue
        if cat and cat not in (x["categorie"], x["facility_type"]):
            continue
        if g and g != x["code_gouv_sante"] or d and d != code(x["delegation"]):
            continue
        if p.avec_gps is not None and bool(x["sites"]) != p.avec_gps:
            continue
        if any(
            getattr(p, k) is not None and getattr(p, k) != x[k]
            for k in [
                "statut",
                "legal_status",
                "care_level",
                "niveau_csb",
                "code_postal",
            ]
        ):
            continue
        if all(w in search[x["tn_finess_id"]] for w in words):
            result.append(x)
    return scope, result


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/docs")


@app.get("/healthz")
def health():
    return {"status": "ok", "version": VERSION, "fiches": len(fiches)}


@app.get("/v1/meta")
def metadata():
    return meta


@app.get("/v1/gouvernorats")
def territoires():
    return regions


@app.get("/v1/statistiques")
def nationales(
    annee: int | None = Query(
        None, ge=2016, le=max(r["annee"] for r in series["data"])
    ),
    categorie: Literal["HG", "IS", "HR", "HC", "CSB"] | None = None,
):
    """Série nationale INS, distincte du nombre de fiches de /stats."""
    return {
        **series,
        "data": [
            r
            for r in series["data"]
            if (not annee or r["annee"] == annee)
            and (not categorie or r["categorie"] == categorie)
        ],
    }


@app.get("/v1/etablissements", response_model=Liste)
@app.get("/etablissements", response_model=Liste)
def liste(request: Request, p: Annotated[Page, Query()]):
    """Sans filtre, `/etablissements` utilise `perimetre=tous` et `/v1/etablissements`
    utilise `perimetre=socle`. Précisez `perimetre=tous` pour comparer la liste
    versionnée avec `/v1/stats`. Sans périmètre explicite, PMI et SALLE
    sélectionnent le complément. Les unités et la revue restent hors liste.
    """
    scope, found = query(p, request.url.path.startswith("/v1/"))
    return dict(
        **credits,
        perimetre=scope,
        total=len(found),
        page=p.page,
        limite=p.limite,
        pages=math.ceil(len(found) / p.limite),
        data=found[(p.page - 1) * p.limite : p.page * p.limite],
    )


@app.get("/v1/etablissements/proximite", response_model=Proximite)
@app.get("/etablissements/proximite", response_model=Proximite)
def proximite(p: Annotated[Nearby, Query()]):
    """Distance géodésique WGS 84, rayon en km, au plus 500.

    Les deux routes utilisent `perimetre=tous` par défaut, y compris
    `/v1/etablissements/proximite`. Seuls les sites géolocalisés sont examinés.
    La liste est partielle et ne fournit ni trajet ni recommandation de soins.
    """
    found = {x["tn_finess_id"] for x in query(p)[1]}
    out = []
    tested = 0
    for x, s in places:
        if x["tn_finess_id"] not in found:
            continue
        tested += 1
        km = geodesic((p.lat, p.lon), (s["latitude"], s["longitude"])).km
        if km <= p.rayon_km:
            out.append({"distance_km": round(km, 6), "etablissement": x, "site": s})
    out.sort(key=lambda t: (t["distance_km"], t["site"]["id"]))
    return dict(**credits, total=len(out), sites_examines=tested, data=out)


@app.get("/v1/etablissements/{tn_finess_id}", response_model=Detail)
@app.get("/etablissements/{tn_finess_id}", response_model=Detail)
def detail(tn_finess_id: str):
    """Accepte l’identifiant du registre, la clé historique ou la référence du fichier.

    Le détail résout aussi les unités rattachées et les observations en revue
    (par exemple `HC-0070`). Vérifiez `data.perimetre` avant tout décompte.
    Les valeurs `unite` et `revue` restent hors des listes et des statistiques.
    """
    x = lookup(tn_finess_id)
    return dict(
        **credits,
        data=x,
        unites=[v for v in units if v["rattachement_id"] == x["tn_finess_id"]],
    )


@app.get("/entites/{ej_id}", response_model=Entite)
def organisation(ej_id: str):
    if ej_id not in entities:
        raise HTTPException(404, "Entité inconnue")
    return dict(
        **credits,
        data=entities[ej_id],
        structures=[
            x["tn_finess_id"]
            for x in fiches
            if x["entite_juridique"] and x["entite_juridique"]["id"] == ej_id
        ],
    )


@app.get("/unites", response_model=Unites)
def composantes():
    return dict(**credits, data=units)


@app.get("/v1/stats", response_model=Stats)
@app.get("/stats", response_model=Stats)
def stats(p: Annotated[Params, Query()]):
    """Les deux routes utilisent `perimetre=tous` par défaut. Pour retrouver le
    périmètre par défaut de `/v1/etablissements`, utilisez `/v1/stats?perimetre=socle`.
    Les types et les catégories se recoupent. Les unités et la revue sont exclues.
    """
    scope, selected = query(p)
    c = Counter(x["categorie"] for x in selected)
    return dict(
        **credits,
        perimetre=scope,
        total=len(selected),
        par_categorie=c,
        geolocalises=sum(bool(x["sites"]) for x in selected),
        par_type=Counter(x["facility_type"] for x in selected),
        par_gouvernorat={
            g: dict(Counter(x["categorie"] for x in selected if x["gouvernorat"] == g))
            for g in sorted({x["gouvernorat"] for x in selected})
        },
    )


@app.get(
    "/v1/sites.geojson", responses={200: {"content": {"application/geo+json": {}}}}
)
def geojson(
    id: str | None = None, q: str | None = Query(None, min_length=1, max_length=100)
):
    words = termes(q)
    key = lookup(id)["tn_finess_id"] if id else None

    def match(f):
        v = f["properties"]
        return (not key or v["tn_finess_id"] == key) and all(
            w in fold(v["nom_osm"] + " " + (v["nom_ar_osm"] or "")) for w in words
        )

    return JSONResponse(
        {**geo, "features": [f for f in geo["features"] if match(f)]},
        media_type="application/geo+json",
    )


@app.get(
    "/v1/exports/fiches.csv",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}}},
)
def export_csv():
    return Response(
        EXPORT_CSV,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=fiches.csv"},
    )


@app.get("/v1/exports/fiches.json")
def export_json():
    return Response(EXPORT_JSON, media_type="application/json")
