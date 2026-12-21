-- Chargement initial atomique. La table temporaire lot(doc jsonb) reçoit le contenu de
-- l'export produit par exporter_sql.py. Échouer sur les collisions plutôt que réattribuer les clés.
BEGIN;
SET LOCAL search_path=finess,public;
CREATE TEMP VIEW e AS SELECT v FROM lot,jsonb_array_elements(doc->'fiches') v;
INSERT INTO gouvernorat SELECT v->>'code_gouv_sante',v->>'nom_fr',v->>'nom_ar' FROM lot,jsonb_array_elements(doc->'regions') v;
INSERT INTO livraison(producteur,url,collecte_le,droits)
SELECT v->>'producteur',v->>'url',(doc->>'date')::date,v->>'droits' FROM lot,jsonb_array_elements(doc->'sources') v;
INSERT INTO entite_juridique(id,nom,statut,texte_creation,verification,source_id)
SELECT DISTINCT j->>'id',j->>'nom',j->>'legal_status',j->>'texte_creation',(j->>'date_verification')::date,l.id
FROM (SELECT v->'entite_juridique' j FROM e) t JOIN livraison l ON l.url=j->>'source_url';
INSERT INTO etablissement
SELECT v->>'tn_finess_id',v->>'id',v->>'reference',v->>'nom_fr',v->>'nom_ar',v->>'categorie_source',
v->>'perimetre',v->>'code_gouv_sante',v->>'delegation',NULL,v->>'localite',v->>'adresse',v->>'code_postal',v->>'statut',(v->>'date_verification')::date FROM e;
INSERT INTO classement
SELECT v->>'tn_finess_id',(v->>'date_verification')::date,v->>'categorie',v->>'facility_type',(v->>'niveau_csb')::smallint,(v->>'care_level')::smallint,v->>'university_status',NULL FROM e;
INSERT INTO gestion
SELECT v->>'tn_finess_id',j.id,(v->>'date_verification')::date,NULL,j.source_id FROM e JOIN entite_juridique j ON j.id=v->'entite_juridique'->>'id';
INSERT INTO assertion(etablissement_id,source_id,dimension,valeur,date_document,verification)
SELECT v->>'tn_finess_id',l.id,a->>'dimension',a->>'valeur',(a->>'date_document')::date,(a->>'date_verification')::date
FROM e CROSS JOIN LATERAL jsonb_array_elements(v->'historique') a JOIN livraison l ON l.url=a->>'source_url';
INSERT INTO observation SELECT l.id,v->>'reference',v->>'tn_finess_id',v FROM e JOIN livraison l ON l.url=v->'sources'->>0;
INSERT INTO rattachement
SELECT v->>'tn_finess_id',v->>'rattachement_id','unite',(v->>'date_verification')::date,a.source_id,NULL
FROM e JOIN assertion a ON a.etablissement_id=v->>'tn_finess_id' AND a.dimension='rattachement';
CREATE TEMP VIEW points AS SELECT f->'properties' p,f->>'id' osm,f->'geometry'->'coordinates' xy FROM lot,jsonb_array_elements(doc->'geo'->'features') f;
INSERT INTO site
SELECT p->>'site_id',osm,p->>'nom_osm',p->>'nom_ar_osm',ST_SetSRID(ST_MakePoint((xy->>0)::float8,(xy->>1)::float8),4326)::geography,
b.code_gouv,NULL,NULL,b.verification,l.id FROM points JOIN etablissement b ON b.id=p->>'tn_finess_id' JOIN livraison l ON l.url=p->>'lien';
INSERT INTO implantation SELECT p->>'tn_finess_id',p->>'site_id',NULL,b.verification,p->>'methode' FROM points JOIN etablissement b ON b.id=p->>'tn_finess_id';
INSERT INTO statistique SELECT l.id,(s->>'annee')::int,s->>'categorie','TN',(s->>'nombre')::integer
FROM lot JOIN livraison l ON l.url=doc->'ins'->'source'->>'url' CROSS JOIN LATERAL jsonb_array_elements(doc->'ins'->'data') s;
DO $$ BEGIN
IF (SELECT count(*) FROM annuaire)<>1607 OR (SELECT count(*) FROM site)<>109 OR
(SELECT count(*) FROM rattachement)<>2 OR (SELECT count(*) FROM gestion)<>30 OR (SELECT count(*) FROM statistique)<>45 OR
(SELECT count(*) FROM observation)<>1610 OR (SELECT count(*) FROM assertion)<>(SELECT sum(jsonb_array_length(v->'historique')) FROM e)
THEN RAISE EXCEPTION 'Édition incomplète'; END IF; END $$;
DROP VIEW points,e;
COMMIT;

