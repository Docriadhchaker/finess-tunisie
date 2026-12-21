-- PostgreSQL 15+ et PostGIS 3. Schéma vide, à appliquer une fois.
BEGIN;
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE SCHEMA finess;
SET LOCAL search_path = finess, public;
CREATE TABLE gouvernorat (
  code text PRIMARY KEY CHECK (code ~ '^[0-9]{2}$'),
  libelle_fr text NOT NULL, libelle_ar text NOT NULL
);
CREATE TABLE delegation (
  code_gouv text NOT NULL REFERENCES gouvernorat,
  code_delegation text NOT NULL, libelle_fr text NOT NULL, libelle_ar text,
  PRIMARY KEY(code_gouv,code_delegation)
);
CREATE TABLE livraison (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, producteur text NOT NULL,
  url text NOT NULL, identifiant_source text, droits text, publie_le date, collecte_le date NOT NULL,
  empreinte_sha256 text CHECK(empreinte_sha256 ~ '^[a-f0-9]{64}$'),
  UNIQUE(url,collecte_le)
);
CREATE TABLE entite_juridique (
  id text PRIMARY KEY DEFAULT ('TN-FINESS-EJ-'||replace(gen_random_uuid()::text,'-',''))
    CHECK(id ~ '^TN-FINESS-EJ-[0-9a-f]{32}$'),
  nom text NOT NULL, statut text NOT NULL CHECK(statut IN ('EPA','EPS','prive','autre')),
  texte_creation text, verification date NOT NULL, validite daterange,
  source_id bigint NOT NULL REFERENCES livraison,
  successeur text REFERENCES entite_juridique, CHECK (successeur IS DISTINCT FROM id)
);
CREATE TABLE convention_cnam (
  entite_id text REFERENCES entite_juridique, numero text NOT NULL,
  validite daterange NOT NULL CHECK(NOT isempty(validite)), source_id bigint NOT NULL REFERENCES livraison,
  PRIMARY KEY(entite_id,numero,validite)
);
CREATE TABLE etablissement (
  id text PRIMARY KEY DEFAULT ('TN-FINESS-EG-'||replace(gen_random_uuid()::text,'-',''))
    CHECK(id ~ '^TN-FINESS-(EG|UN)-[0-9a-f]{32}$'),
  ancien_id text UNIQUE, reference_edition text UNIQUE NOT NULL,
  nom_fr text NOT NULL, nom_ar text, categorie_source text NOT NULL,
  perimetre text NOT NULL CHECK(perimetre IN ('socle','complement','unite','revue')),
  code_gouv text NOT NULL REFERENCES gouvernorat, delegation_brute text, code_delegation text,
  localite text, adresse text, cp text CHECK(cp ~ '^[0-9]{4}$'),
  statut text NOT NULL DEFAULT 'inconnu' CHECK(statut IN ('actif','ferme','en_renovation','inconnu')),
  verification date NOT NULL,
  FOREIGN KEY(code_gouv,code_delegation) REFERENCES delegation,
  CHECK ((id LIKE 'TN-FINESS-UN-%')=(perimetre='unite'))
);
CREATE TABLE classement (
  etablissement_id text REFERENCES etablissement, verification date NOT NULL,
  categorie text NOT NULL CHECK (categorie IN ('HC','HR','EPS','CSB','PMI','SALLE','UNITE')),
  type_structure text NOT NULL CHECK(type_structure IN ('CHU','HOPITAL','INSTITUT_SPECIALISE','CENTRE_SPECIALISE','COMPLEXE_SANITAIRE','CLINIQUE_DENTAIRE','HR','HC','CSB','SALLE','PMI','UNITE')),
  niveau_csb smallint CHECK (niveau_csb IS NULL OR (niveau_csb BETWEEN 1 AND 4 AND type_structure='CSB')),
  ligne smallint CHECK (ligne BETWEEN 1 AND 3), vocation text CHECK(vocation IN ('HU','non_universitaire')),
  periode_effet daterange, PRIMARY KEY(etablissement_id,verification)
);
CREATE TABLE gestion (
  etablissement_id text REFERENCES etablissement, entite_id text REFERENCES entite_juridique,
  verification date NOT NULL, periode_effet daterange, source_id bigint NOT NULL REFERENCES livraison,
  PRIMARY KEY(etablissement_id,entite_id,verification)
);
CREATE TABLE rattachement (
  enfant text REFERENCES etablissement, parent text REFERENCES etablissement,
  nature text CHECK(nature IN ('unite','hebergement','administratif')), verification date NOT NULL,
  source_id bigint NOT NULL REFERENCES livraison, validite daterange,
  PRIMARY KEY(enfant,parent,nature,verification), CHECK(enfant<>parent)
);
CREATE TABLE site (
  id text PRIMARY KEY DEFAULT ('TN-FINESS-SI-'||replace(gen_random_uuid()::text,'-',''))
    CHECK(id ~ '^TN-FINESS-SI-[0-9a-f]{32}$'),
  objet_osm text UNIQUE, nom text, nom_ar text, point geography(Point,4326),
  code_gouv text NOT NULL REFERENCES gouvernorat, code_delegation text, adresse text,
  verification date NOT NULL, source_id bigint NOT NULL REFERENCES livraison,
  FOREIGN KEY(code_gouv,code_delegation) REFERENCES delegation
);
CREATE INDEX sites_position ON site USING gist(point);
CREATE TABLE implantation (
  etablissement_id text REFERENCES etablissement, site_id text REFERENCES site, validite daterange,
  verification date NOT NULL, methode text NOT NULL, PRIMARY KEY(etablissement_id,site_id,verification)
);
CREATE TABLE observation (
  source_id bigint REFERENCES livraison, repere text NOT NULL, etablissement_id text REFERENCES etablissement,
  donnees jsonb NOT NULL, PRIMARY KEY(source_id,repere)
);
CREATE TABLE assertion (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  etablissement_id text NOT NULL REFERENCES etablissement, source_id bigint NOT NULL REFERENCES livraison,
  dimension text NOT NULL, valeur text NOT NULL, date_document date, effet daterange, verification date NOT NULL
);
CREATE TABLE statistique (
  source_id bigint REFERENCES livraison, annee smallint, categorie text, territoire text,
  nombre integer NOT NULL CHECK(nombre>=0), PRIMARY KEY(source_id,annee,categorie,territoire)
);
CREATE INDEX etablissements_region ON etablissement(code_gouv,code_delegation);
CREATE INDEX decisions_par_structure ON assertion(etablissement_id,verification);
CREATE VIEW annuaire AS SELECT e.*,c.categorie,c.type_structure,c.niveau_csb,c.ligne,c.vocation
FROM etablissement e JOIN classement c ON e.id=c.etablissement_id AND e.verification=c.verification
WHERE e.perimetre IN ('socle','complement');
COMMIT;
-- ST_DWithin(site.point, ST_SetSRID(ST_MakePoint(lon,lat),4326)::geography, rayon_km*1000)

