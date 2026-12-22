"""Modèle métier. Une structure, une organisation juridique et un site ont des cycles de vie distincts."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

VERSION = "1.1.1"
VERSION_DONNEES = "1.1.0"
DATE = "2026-12-21"
Categorie = Literal["EPS", "HR", "HC", "CSB", "PMI", "SALLE", "UNITE"]
TypeStructure = Literal[
    "CHU",
    "HOPITAL",
    "INSTITUT_SPECIALISE",
    "CENTRE_SPECIALISE",
    "COMPLEXE_SANITAIRE",
    "CLINIQUE_DENTAIRE",
    "HR",
    "HC",
    "CSB",
    "SALLE",
    "PMI",
    "UNITE",
]
Type = TypeStructure  # Compatibilité avec les imports existants.
Statut = Literal["actif", "ferme", "en_renovation", "inconnu"]
Legal = Literal["EPS", "EPA", "prive", "autre"]
CareLevel = Literal[1, 2, 3]
NiveauCSB = Literal[1, 2, 3, 4]
Id = Annotated[
    str,
    Field(
        pattern=r"^TN-FINESS-(EG|EJ|SI|UN)-[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}$"
    ),
]


class Modele(BaseModel):
    model_config = ConfigDict(extra="forbid")


# Sources et formats documentaires de l'édition, également décrits dans OpenAPI.
class SourceCatalogue(Modele):
    titre: str
    producteur: str
    jeu: str
    ressource: str
    url: str
    fichier: str
    modification: date
    collecte_utc: str
    licence: str
    conditions: str
    indicateur_ckan_isopen: bool
    sha256: str


class SourceINS(Modele):
    titre: str
    producteur: str
    diffuseur: str
    url: str
    modification: date
    collecte_utc: str
    licence: str
    conditions: str
    sha256: str
    controle: str


class SourceOSM(Modele):
    titre: str
    producteur: str
    licence: str
    conditions: str
    url: str
    fichier: str
    collecte_utc: str
    sha256_pbf: str
    sha256: str
    traitement: str


class Sources(Modele):
    csb: SourceCatalogue
    hc: SourceCatalogue
    eps: SourceCatalogue
    ins: SourceINS
    osm: SourceOSM


class Perimetres(Modele):
    socle: int
    complement: int
    tous: int
    unites: int
    revue: int


class Geographie(Modele):
    sites_osm: int
    licence: str
    attribution: str


class Metadonnees(Modele):
    version: str = Field(
        description="Version du lot documentaire. Voir /healthz pour l’API."
    )
    edition: date
    attribution: str
    limites: str
    sources: Sources
    references: dict[str, str]
    perimetres: Perimetres
    effectifs: dict[str, int]
    geographie: Geographie
    avertissement: str
    regles: str


class Gouvernorat(Modele):
    code_gouv_sante: str
    nom_fr: str
    nom_ar: str
    effectifs: dict[str, int]


class Gouvernorats(Modele):
    attribution: str
    data: list[Gouvernorat]


CategorieINS = Literal["HG", "IS", "HR", "HC", "CSB"]


class Statistique(Modele):
    annee: int
    categorie: CategorieINS
    libelle: str
    nombre: int


class SerieINS(Modele):
    source: SourceINS
    niveau: str
    unite: str
    data: list[Statistique]


class Point(Modele):
    type: Literal["Point"]
    coordinates: tuple[float, float] = Field(
        description="Longitude puis latitude en WGS 84."
    )


class ProprietesSite(Modele):
    id_fiche: str
    tn_finess_id: Id
    site_id: Id
    nom_osm: str
    nom_ar_osm: str | None
    lien: str
    date_objet: date
    methode: Literal["noeud", "point_interieur"]
    statut: str


class ObjetGeoJSON(Modele):
    type: Literal["Feature"]
    id: str
    geometry: Point
    properties: ProprietesSite


class SitesGeoJSON(Modele):
    type: Literal["FeatureCollection"]
    attribution: str
    source: SourceOSM
    limites: str
    features: list[ObjetGeoJSON]


class PersonneMorale(Modele):
    id: Id
    nom: str
    legal_status: Legal
    convention_cnam: bool | None = None
    texte_creation: str
    source_url: str
    date_verification: date
    debut: date | None = None
    fin: date | None = None

    @model_validator(mode="after")
    def verifier_dates(self):
        if self.debut and self.fin and self.fin < self.debut:
            raise ValueError("fin doit être postérieure ou égale à debut")
        return self


class Site(Modele):
    id: Id
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)
    osm: str
    nom_osm: str
    nom_ar_osm: str | None
    date_objet: date
    methode: Literal["noeud", "point_interieur"]
    source_url: str
    attribution: str = "© contributeurs OpenStreetMap · ODbL 1.0"
    precision: str = "Position indicative, entrée non vérifiée"


class Assertion(Modele):
    dimension: Literal[
        "categorie",
        "statut_juridique",
        "classe_portail",
        "budget",
        "rattachement",
        "nom",
        "decision",
    ]
    valeur: str
    source_url: str
    date_document: date | None = None
    debut_effet: date | None = None
    fin_effet: date | None = None
    date_verification: date

    @model_validator(mode="after")
    def verifier_dates(self):
        if self.debut_effet and self.fin_effet and self.fin_effet < self.debut_effet:
            raise ValueError("fin_effet doit être postérieure ou égale à debut_effet")
        return self


class Fiche(Modele):
    tn_finess_id: Id
    id: str
    reference: str
    perimetre: Literal["socle", "complement", "unite", "revue"]
    nom_fr: str = Field(min_length=1)
    nom_ar: str | None = None
    alias: list[str] = Field(default_factory=list)
    categorie: Categorie
    categorie_source: str
    facility_type: TypeStructure
    care_level: CareLevel | None = None
    niveau_csb: NiveauCSB | None = None
    legal_status: Legal | None = None
    university_status: Literal["HU", "non_universitaire"] | None = None
    statut: Statut = "inconnu"
    code_gouv_sante: str = Field(pattern=r"^[0-9]{2}$")
    gouvernorat: str
    delegation: str | None = None
    localite: str | None = None
    code_postal: str | None = Field(default=None, pattern=r"^[0-9]{4}$")
    adresse: str | None = None
    code_source: str | None = None
    source: str
    date_ressource: date | None = None
    date_verification: date
    rangs: list[int] = Field(default_factory=list)
    sources: list[str] = Field(min_length=1)
    historique: list[Assertion] = Field(min_length=1)
    alertes: list[str] = Field(default_factory=list)
    entite_juridique: PersonneMorale | None = None
    rattachement_id: Id | None = None
    sites: list[Site] = Field(default_factory=list)

    @model_validator(mode="after")
    def verifier(self):
        unite = self.categorie == "UNITE"
        if (self.perimetre == "unite") != unite:
            raise ValueError("perimetre=unite et categorie=UNITE doivent coïncider")
        if self.facility_type == "UNITE" and not unite:
            raise ValueError("facility_type=UNITE exige categorie=UNITE")
        if unite and self.rattachement_id is None:
            raise ValueError("Une unité exige un rattachement_id")
        if self.rattachement_id and not self.rattachement_id.startswith(
            "TN-FINESS-EG-"
        ):
            raise ValueError("rattachement_id doit commencer par TN-FINESS-EG-")
        prefixe = "TN-FINESS-UN-" if unite else "TN-FINESS-EG-"
        if not self.tn_finess_id.startswith(prefixe):
            raise ValueError(
                f"tn_finess_id doit commencer par {prefixe} pour {self.categorie}"
            )
        if any(not s.id.startswith("TN-FINESS-SI-") for s in self.sites):
            raise ValueError(
                "L’identifiant de chaque site doit commencer par TN-FINESS-SI-"
            )
        if self.categorie in ("PMI", "SALLE") and self.perimetre != "complement":
            raise ValueError(f"categorie={self.categorie} exige perimetre=complement")
        if (self.categorie == "CSB") != (self.facility_type == "CSB"):
            raise ValueError("categorie=CSB et facility_type=CSB doivent coïncider")
        if self.niveau_csb is not None and self.facility_type != "CSB":
            raise ValueError("niveau_csb exige facility_type=CSB")
        if self.entite_juridique:
            if not self.entite_juridique.id.startswith("TN-FINESS-EJ-"):
                raise ValueError("entite_juridique.id doit commencer par TN-FINESS-EJ-")
            if self.legal_status != self.entite_juridique.legal_status:
                raise ValueError(
                    "legal_status doit correspondre à entite_juridique.legal_status"
                )
        if self.categorie == "EPS":
            if self.legal_status != "EPS":
                raise ValueError("categorie=EPS exige legal_status=EPS")
            if self.entite_juridique is None:
                raise ValueError("categorie=EPS exige une entite_juridique")
        return self
