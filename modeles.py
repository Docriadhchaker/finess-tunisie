"""Modèle métier. Une structure, une organisation juridique et un site ont des cycles de vie distincts."""

from datetime import date
from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field, model_validator

VERSION = "1.1.0"
DATE = "2026-12-21"
Categorie = Literal["CHU", "CSB", "HR", "HC", "EPS", "PMI", "SALLE"]
Type = Literal[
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
Statut = Literal["actif", "ferme", "en_renovation", "inconnu"]
Legal = Literal["EPS", "EPA", "prive", "autre"]
Id = Annotated[str, Field(pattern=r"^TN-FINESS-(EG|EJ|SI|UN)-[0-9a-f]{32}$")]


class Modele(BaseModel):
    model_config = ConfigDict(extra="forbid")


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


class Fiche(Modele):
    tn_finess_id: Id
    id: str
    reference: str
    perimetre: Literal["socle", "complement", "unite", "revue"]
    nom_fr: str = Field(min_length=1)
    nom_ar: str | None = None
    alias: list[str] = []
    categorie: Literal["EPS", "HR", "HC", "CSB", "PMI", "SALLE", "UNITE"]
    categorie_source: str
    facility_type: Type
    care_level: Literal[1, 2, 3] | None = None
    niveau_csb: Literal[1, 2, 3, 4] | None = None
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
    rangs: list[int] = []
    sources: list[str] = Field(min_length=1)
    historique: list[Assertion] = Field(min_length=1)
    alertes: list[str] = []
    entite_juridique: PersonneMorale | None = None
    rattachement_id: Id | None = None
    sites: list[Site] = []

    @model_validator(mode="after")
    def verifier(self):
        def control(ok):
            if not ok:
                raise ValueError("Liaison ou classification incohérente")

        control(
            self.tn_finess_id.startswith(
                "TN-FINESS-UN-" if self.categorie == "UNITE" else "TN-FINESS-EG-"
            )
        )
        control(all(s.id.startswith("TN-FINESS-SI-") for s in self.sites))
        control(self.niveau_csb is None or self.facility_type == "CSB")
        if self.entite_juridique:
            control(
                self.entite_juridique.id.startswith("TN-FINESS-EJ-")
                and self.legal_status == self.entite_juridique.legal_status
            )
        if self.categorie == "EPS":
            control(self.legal_status == "EPS" and self.entite_juridique is not None)
        if self.categorie == "UNITE":
            control(self.rattachement_id and self.perimetre == "unite")
        return self
