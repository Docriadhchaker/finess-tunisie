# Journal des éditions

[Retour au registre](README.md) · [Sources documentaires](SOURCES.md) · [Méthodologie](METHODOLOGIE.md)

## 22 décembre 2026 · API 1.1.1

La version de l’API évolue indépendamment du lot. `/healthz`, l’en-tête `X-API-Version` et le contrat OpenAPI indiquent la version du service. `/v1/meta` décrit toujours les données 1.1.0 du 21 décembre 2026. Les 1 607 fiches, les 1 749 identifiants et les sources restent inchangés.

### Pour les intégrateurs

Les 17 routes et leurs périmètres sont conservés. Un paramètre inconnu ou un identifiant vide dans `/v1/sites.geojson` déclenche désormais une erreur `422`. Vérifiez les noms de paramètres et omettez les filtres inutilisés. Une référence renseignée mais introuvable donne toujours `404`.

Le contrat décrit les réponses de santé, les métadonnées, les gouvernorats, les statistiques INS, le GeoJSON et les deux exports. Il précise aussi les erreurs et les réponses conditionnelles `304`.

### Pour les contributeurs

La reconstruction s’arrête si le registre d’identifiants manque ou si une association publiée change. Chaque texte juridique doit avoir une date documentaire et une source explicites. Le [guide de contribution](CONTRIBUTING.md) présente les formulaires de signalement et les commandes de contrôle des empreintes.

L’import et l’API reconnaissent les mêmes variantes de gouvernorat, dont « El Kef » et « La Manouba ». Deux libellés territoriaux inconnus ne suffisent plus à établir un rapprochement par nom. Si vous déployez les modules Python séparément, incluez désormais `territoires.py` aux côtés de `api.py` et de `modeles.py`. Le Dockerfile le fait automatiquement.

## 21 décembre 2026 · API 1.1.0

### De 1 565 à 1 607 fiches

L’édition reprend les références de [`sources/v1.json`](sources/v1.json) et applique les arbitrages consignés dans [`sources/decisions.json`](sources/decisions.json). Pour suivre la migration, il faut distinguer les ajouts, les reclassements et les observations qui sortent des agrégats.

| Opération | Effet sur le nombre de fiches |
|---|---:|
| Annuaire antérieur | 1 565 |
| Ajout de 29 hôpitaux régionaux, 9 EPS et 5 hôpitaux de circonscription | +43 |
| Reclassement de deux fiches existantes de `HC` en `HR` | 0 |
| Mise en revue de l’observation historique `HC-0070` | −1 |
| **Registre publié** | **1 607** |

Les 1 565 correspondances entre `reference` et `id` sont conservées, y compris celle qui passe en revue. Avec cette observation et les deux unités rattachées, le détail de l’API donne accès à **1 610 entrées**. Les listes et les statistiques du registre portent sur les **1 607 fiches autonomes**.

### Comment lire les 36 entrées de l’annuaire régional

| Décision | Entrées | Justification |
|---|---:|---|
| Hôpitaux régionaux (`HR`) | 29 | Le classement sanitaire et le rapprochement budgétaire sont documentés pour chaque fiche. |
| Hôpitaux universitaires de statut `EPS` | 5 | Les hôpitaux de Mahdia, Nabeul, Médenine, Bizerte et Kairouan sont comptés parmi les `EPS`, avec `facility_type="CHU"`. |
| Unités rattachées | 2 | La maternité de Béja et l’unité chirurgicale des Aghlabites restent consultables séparément. |

La désignation conjointe du centre de maternité et de l’hôpital régional de Béja étaye leur rattachement documentaire, qui reste à confirmer auprès des institutions. À Kairouan, l’appel d’offres et l’atlas régional relient les Aghlabites à l’hôpital Ibn El Jazzar. Les deux rattachements figurent dans [`data/unites.json`](data/unites.json), sans fusion des sites.

### Pourquoi le registre compte 31 HR

Aux 29 hôpitaux régionaux issus de l’annuaire s’ajoutent **Tabarka** (`HC-0060`) et **Nefta** (`HC-0048`). Tous deux figurent dans le projet annuel de performance Santé 2024 et dans la loi de finances pour 2026, aux lignes 193 et 208 respectivement. Le registre conserve `categorie_source="HC"`, retient `categorie="HR"` et maintient les identifiants historiques. Les documents consultés ne permettent de dater précisément aucun des deux reclassements.

Chaque HR correspond à une ligne distincte de la série **186 à 216** du budget 2026. Cette concordance aide à identifier les établissements. La classification sanitaire repose aussi sur les documents de santé, car une ligne budgétaire peut désigner une entité dont le périmètre diffère de celui d’un lieu de soins.

### Cinq ajouts en circonscription et un autre classement divergent

Les lignes **181 à 185** de la même loi de finances emploient un libellé régional pour cinq établissements que le portail de la Santé classe en `HC`. Nous avons retenu la catégorie du portail et conservé l’alerte `libelle_budgetaire_regional` sur chaque fiche.

| Ligne | Hôpital | Référence | Élément complémentaire |
|---:|---|---|---|
| 181 | Sers | `MS-33-SERS` | Statut juridique à documenter |
| 182 | Chrarda | `MS-41-CHRARDA` | Statut juridique à documenter |
| 183 | Joumine | `MS-23-JOUMINE` | Statut juridique à documenter |
| 184 | Hencha | `JO-2024-232` | Décret `2024-232` de création en tant que HC de statut EPA |
| 185 | Kalet Snen | `JO-2024-233` | Décret `2024-233` de création en tant que HC de statut EPA |

À El Hamma (`HC-0055`), la divergence concerne le projet annuel de performance 2024, qui mentionne un HR. La fiche conserve le classement `HC` du portail et l’alerte `classement_divergent`.

### Kalaâ Kébira · deux références, une seule fiche comptée

La référence `HC-0097` identifie l’hôpital Habib Bayar de Kalaâ Kébira par son nom et par la ligne budgétaire 109. Pour `HC-0070`, il reste à déterminer s’il s’agit du même hôpital ou d’un établissement distinct. L’observation reste dans [`data/revue.json`](data/revue.json), accessible par son ancienne référence. Les deux identités restent séparées, sans transfert de contact ni de point géographique.

### Du répertoire de 22 EPS aux 28 statuts documentés

L’annuaire ministériel des EPS reprend 19 fiches historiques. « Institut national de neurologie » et « Institut Mongi Ben Hamida » désignent une même fiche (`EPS-0013`). À ces 19 fiches s’ajoutent l’Institut Pasteur de Tunis, le Centre de traumatologie et des grands brûlés de Ben Arous et le Complexe sanitaire de Djebel Oust.

Les cinq hôpitaux universitaires de l’annuaire régional et la Clinique de médecine et chirurgie dentaire de Monastir (`JO-2024-234`) portent le total à **28 EPS documentés**. Ce nombre décrit le périmètre de l’édition, qui exclut les hôpitaux militaires. Le portail indique `HU` pour 26 de ces fiches. Le type `CHU` est réservé aux 18 hôpitaux concernés, tandis que les autres structures gardent leur type propre.

### Première ligne et séries nationales

Le registre distingue 1 093 CSB, 112 centres de PMI et 231 salles de soins. La Carte sanitaire 2023 inclut notamment 92 PMI dans son total de 2 102 centres de soins de santé de base (CSSB). Le chiffre de 2 104 diffusé par l’INS se rapporte à 2024. Les différences de millésime et d’unité de compte empêchent de déduire un taux de couverture nationale par simple division.

### Couche géographique

Les 82 points de l’édition précédente sont complétés par 27 objets OSM contrôlés sur leur emprise, soit 109 sites. Les [critères géographiques](SOURCES.md#géographie) décrivent le contrôle des emprises et les conditions de diffusion de la couche.

### Validation SQL

Le test local du chargement a utilisé PostgreSQL embarqué dans PGlite avec son extension PostGIS expérimentale. Avant la bascule, rejouez l’import sur l’instance PostgreSQL/PostGIS cible dans une base vide. [`schema/charger.sql`](schema/charger.sql) vérifie les totaux avant de valider la transaction. Une seconde installation sur le même schéma doit échouer.
