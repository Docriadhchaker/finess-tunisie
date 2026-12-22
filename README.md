# FINESS Tunisie

D’un annuaire tunisien à l’autre, un même hôpital peut apparaître sous plusieurs noms ou changer de catégorie. FINESS Tunisie rapproche ces mentions pour que chercheurs, ingénieurs et institutions puissent comparer les territoires et prototyper des services de santé numérique. L’**API 1.1.1** du dépôt conserve les **1 607 fiches** de l’édition **1.1.0 du 21 décembre 2026** et les identifiants `TN-FINESS` propres au projet.

**[Essayer l’API dans Swagger](https://finess-tunisie.vercel.app/docs)** · [Contrat en ligne](https://finess-tunisie.vercel.app/openapi.json) · [État du service](https://finess-tunisie.vercel.app/healthz) · [Proposer une correction](CONTRIBUTING.md)

> **Périmètre et limites**
>
> La vérification est exclusivement documentaire. Le registre reste partiel et ses clés sont indépendantes des identifiants administratifs tunisiens et du FINESS français. La date de la source, celle de sa vérification et la date d’effet juridique peuvent différer.
>
> L’ouverture, les spécialités disponibles et l’accès aux urgences restent inconnus. Toutes les fiches portent `statut="inconnu"`. Les distances géodésiques concernent 109 sites dont les entrées restent à vérifier. Elles ne permettent pas d’orienter un patient.

## Interroger l’API publique

Le service est accessible sans clé à l’adresse [`https://finess-tunisie.vercel.app`](https://finess-tunisie.vercel.app/). Le déploiement est indépendant de GitHub. [`/healthz`](https://finess-tunisie.vercel.app/healthz) indique la version qui répond en ligne et [`/v1/meta`](https://finess-tunisie.vercel.app/v1/meta) celle des données. Pour développer avec cette révision du dépôt, consultez le [contrat versionné](openapi.json).

```sh
# Comparer la première page et les statistiques sur le même périmètre
curl -sS 'https://finess-tunisie.vercel.app/v1/etablissements?perimetre=tous&limite=10'
curl -sS 'https://finess-tunisie.vercel.app/v1/stats?perimetre=tous'
```

## Que compte le registre ?

Les fiches des 24 gouvernorats sont comptées une seule fois, par `categorie` et `perimetre`, à partir de [`data/clean_finess_tn.json`](data/clean_finess_tn.json).

| Catégorie | Libellé | `socle` | `complement` | Total |
|---|---|---:|---:|---:|
| `CSB` | Centre de santé de base | 1 093 | 0 | 1 093 |
| `HC` | Hôpital de circonscription | 112 | 0 | 112 |
| `HR` | Hôpital régional | 31 | 0 | 31 |
| `EPS` | Établissement public de santé | 28 | 0 | 28 |
| `SALLE` | Salle de soins | 0 | 231 | 231 |
| `PMI` | Centre de protection maternelle et infantile | 0 | 112 | 112 |
| **Ensemble** | | **1 264** | **343** | **1 607** |

**Repères de lecture**

- **Type de structure.** Le portail ministériel attribue la mention `HU` (hôpital universitaire) à 26 structures. Par convention, seuls les 18 hôpitaux de ce groupe sont classés comme centres hospitalo-universitaires (`CHU`). Ils font déjà partie des 28 `EPS`.
- **Statut juridique.** Le champ `legal_status` distingue notamment les `EPS` des `EPA` (établissements publics à caractère administratif). Le conventionnement avec la Caisse nationale d’assurance maladie (CNAM) reste inconnu.
- **Identifiants.** La clé `tn_finess_id` désigne une structure (`EG`) ou une unité (`UN`). Sur l’unité, `rattachement_id` désigne son parent. Une personne morale (`EJ`) et un site géographique (`SI`) ont chacun leur propre clé. Voir les [règles d’identité](METHODOLOGIE.md#préserver-les-identifiants).
- **Couverture.** Parmi les 1 607 fiches, 109 ont un site géolocalisé, 57 un nom arabe et 30 une entité juridique documentée. Seuls 32 des 1 093 CSB sont géolocalisés. Ces effectifs décrivent le registre public et ne mesurent pas la couverture sanitaire nationale.
- **Sources.** L’Institut national de la statistique (INS) diffuse les séries nationales. Les points proviennent d’OpenStreetMap (OSM), sous Open Database License (ODbL 1.0).

## Pourquoi cette API ?

Pour une analyse ponctuelle, vous pouvez ouvrir [`data/fiches.csv`](data/fiches.csv). Si vous intégrez le registre à une application, [`api.py`](api.py) vous évite de refaire les jointures et les calculs dans chaque client.

- **Relier les sites aux fiches.** Pour respecter le régime de réutilisation propre à OSM (ODbL 1.0), la couche [`data/sites.geojson`](data/sites.geojson) reste séparée de `data/clean_finess_tn.json` et `data/fiches.csv`. Au démarrage, l’API utilise `properties.tn_finess_id` pour remplir en mémoire les tableaux `sites`, vides dans le JSON de référence.
- **Conserver les anciens liens.** Pour préserver la compatibilité avec la première version, `/v1/etablissements` conserve le périmètre `socle`, qui compte désormais 1 264 fiches. Le détail accepte les références comme `HC-0060`, les anciennes clés `id` et les identifiants `tn_finess_id`.
- **Chercher en français et en arabe.** L’API normalise les termes de recherche et combine les filtres territoriaux, sanitaires et juridiques. Le champ `nom_ar` est renseigné sur 57 fiches.
- **Mesurer la proximité.** L’API calcule les distances sur l’ellipsoïde WGS 84 sans PostGIS et désactive la mise en cache de ces réponses avec `Cache-Control: no-store`.
- **Intégrer le service.** Le contrat [`openapi.json`](openapi.json) décrit les paramètres et les modèles de réponse.

### Deux pièges pour l’intégration

1. **Le périmètre par défaut dépend de la route.** Sans filtre, `/v1/etablissements` utilise `socle`, tandis que `/etablissements`, `/v1/stats` et `/v1/etablissements/proximite` utilisent `tous`. Utilisez `perimetre=tous` pour comparer les résultats sur les 1 607 fiches. Sans `perimetre` explicite, les filtres `categorie=PMI` et `categorie=SALLE` sélectionnent `complement`.
2. **Une fiche accessible en détail peut être hors décompte.** La route `/etablissements/{tn_finess_id}` résout aussi les deux unités rattachées et l’observation `HC-0070` en revue. Vérifiez `data.perimetre` avant de compter la fiche. Seuls `socle` et `complement` alimentent les listes et les agrégats.

## Lancer et interroger le service

Activez un environnement virtuel Python 3.11 et exécutez ces commandes à la racine du dépôt.

```sh
python -m pip install -r requirements.txt
python -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Le service fonctionne hors ligne, sans clé d’accès. Vous pouvez vérifier le [démarrage](http://127.0.0.1:8000/healthz) et consulter le [contrat OpenAPI](http://127.0.0.1:8000/openapi.json) en local. L’interface [Swagger UI](http://127.0.0.1:8000/docs) charge ses ressources depuis un CDN.

### Exemple · retrouver un hôpital après un reclassement

Dans un second terminal, cherchez Tabarka avec sa référence historique.

```sh
curl -sS http://127.0.0.1:8000/etablissements/HC-0060
```

Cet extrait de la réponse montre comment distinguer la catégorie d’origine (`categorie_source`) de celle retenue dans le registre (`categorie`).

```json
{
  "data": {
    "reference": "HC-0060",
    "nom_fr": "Hôpital régional de Tabarka",
    "nom_ar": "المستشفى الجهوي بطبرقة",
    "categorie": "HR",
    "categorie_source": "HC",
    "care_level": 2,
    "statut": "inconnu",
    "perimetre": "socle"
  }
}
```

### Routes en lecture

| Requête `GET` | Résultat |
|---|---|
| `/etablissements` et `/v1/etablissements` | Liste paginée avec `page` et `limite`, 25 fiches par défaut et 100 au maximum par page. |
| `/etablissements?categorie=HR&gouvernorat=21` | Hôpitaux régionaux du gouvernorat de Nabeul. |
| `/etablissements?categorie=EPS` et `/etablissements?categorie=CHU` | Le filtre `categorie` accepte la catégorie de décompte ou le type de structure (`facility_type`). |
| `/etablissements/{tn_finess_id}` et `/v1/etablissements/{tn_finess_id}` | Fiche, sources, historique, sites, unités et entité juridique lorsqu’elle est documentée. |
| `/entites/{ej_id}` | Entité juridique et identifiants des structures associées. |
| `/unites` | Unités et rattachements. |
| `/etablissements/proximite?lat=36.8&lon=10.16&rayon_km=5` et `/v1/etablissements/proximite` | Sites par distance croissante. Les deux routes exigent `lat`, `lon` et `rayon_km`, avec `0 < rayon_km ≤ 500`. |
| `/stats` et `/v1/stats` | Effectifs par catégorie, gouvernorat et type avec les filtres de la liste, sans `page` ni `limite`. |
| `/v1/statistiques?annee=2024` | Série nationale du ministère de la Santé diffusée par l’INS, indépendante du décompte de `/stats`. |
| `/v1/meta` | Sources, millésimes et attributions. |
| `/v1/gouvernorats` | Codes santé et libellés français et arabes des gouvernorats. |
| `/v1/sites.geojson` | Couche OSM avec les clés de liaison. Cherchez un libellé OSM avec `q` ou filtrez une fiche avec `id`. |
| `/v1/exports/fiches.csv` et `/v1/exports/fiches.json` | Exports documentaires sans les géométries OSM. |

Pour retrouver les CSB de La Soukra, combinez les filtres dans `/etablissements?gouvernorat=Ariana&delegation=La%20Soukra&categorie=CSB&statut=inconnu`. La recherche `q` porte sur les noms, alias, adresses, localités, références et codes. Pour `gouvernorat`, utilisez le code santé ou le nom français ou arabe, comme dans `/stats?gouvernorat=تونس`. Le filtre `delegation` écarte les fiches où cette valeur manque. Les filtres `code_postal`, `avec_gps` et `legal_status` permettent d’affiner la sélection.

Distinguez **la ligne de soins** (`care_level`, de 1 à 3) du **type de CSB** (`niveau_csb`, de 1 à 4). Les 1 093 CSB relèvent de la première ligne, mais leur type individuel reste `null`, sans attribution du niveau 1 par défaut. Dans les champs facultatifs, `null` signifie que l’information n’est pas établie.

Le filtre `statut` accepte `actif`, `ferme`, `en_renovation` et `inconnu`. Depuis la version 1.1.1, l’API rejette les paramètres inconnus sur les 17 routes. Si un filtre est facultatif, omettez-le pour obtenir le résultat complet. Par exemple, utilisez `/v1/sites.geojson` sans ajouter `?id=`.

| Code HTTP | Comment corriger la requête |
|---|---|
| `400` | Supprimez un paramètre répété, vérifiez la catégorie, le gouvernorat et le périmètre, ou saisissez un terme de recherche significatif. |
| `404` | Vérifiez la référence ou l’identifiant demandé. |
| `414` | Réduisez la chaîne de paramètres à 2 048 octets au maximum. |
| `422` | Vérifiez les noms, types et bornes des paramètres. Utilisez par exemple `annee=2018` et non `anne=2018`. |

Le champ `detail` contient un message pour les erreurs `400`, `404` et `414`, et une liste d’erreurs de validation pour `422`.

## Ce qui change

La version 1.1.1 protège les identifiants publiés et bloque les références juridiques non documentées.
Le contrat OpenAPI précise les formats des exports et les erreurs de requête.
Le [journal des éditions](CHANGELOG.md) détaille ces corrections et les décisions de classement de l’édition 1.1.0.

## Contribuer

Pour [corriger une fiche](https://github.com/Docriadhchaker/finess-tunisie/issues/new?template=fiche.yml), [proposer des coordonnées](https://github.com/Docriadhchaker/finess-tunisie/issues/new?template=gps.yml) ou [signaler une source](https://github.com/Docriadhchaker/finess-tunisie/issues/new?template=source.yml), indiquez la référence de l’établissement et les éléments qui permettent de vérifier la proposition. Les signalements sont publics. N’y joignez aucune donnée de patient.

Le [guide de contribution](CONTRIBUTING.md) explique la revue, les tests et la mise à jour de `SHA256.txt` avec `python outils/empreintes.py --mettre-a-jour` pour le code et la documentation.

## Reproduire l’édition

Installez les dépendances de développement dans une copie de travail. Les tests et la reconstruction s’exécutent ensuite hors ligne.

```sh
python -m pip install -r requirements-pipeline.txt
python -m pytest -q
python pipeline.py --sortie lot_verifie
```

[`sources/v1.json`](sources/v1.json) conserve les 1 565 fiches historiques et leurs références. [`tests/test_v1.py`](tests/test_v1.py) vérifie la reconstruction, la continuité des identifiants, les décisions de classement et le comportement de l’API. Les tests isolent la reconstruction dans un répertoire temporaire. En ligne de commande, `pipeline.py` régénère aussi `schema/finess.schema.json` dans le projet, même avec `--sortie`.

### Examiner de nouvelles sources

Les deux collectes nécessitent un accès réseau. Choisissez un nouveau répertoire de sortie pour chaque commande.

```sh
# Collecter séparément les vues françaises et arabes des 24 gouvernorats
python collecte.py recollecte_regions
```

```sh
# Télécharger les ressources du catalogue, le tableau INS et les pages ministérielles
python ingestion.py --collecte --sortie recollecte_sources
```

```sh
# Comparer les fichiers locaux au registre et préparer la revue
python ingestion.py "entree.xlsx" "points.geojson" "conventionnes.csv" --sortie imports_01
```

La [méthodologie](METHODOLOGIE.md) décrit les formats acceptés, les rapprochements et la validation humaine. Les clés `TN-FINESS` comportent une classe suivie d’un UUID v4 écrit en 32 caractères hexadécimaux minuscules, sans tirets. Conservez [`sources/identifiants.json`](sources/identifiants.json) avec chaque édition pour garantir leur stabilité.

## Charger PostgreSQL et PostGIS en option

Pour travailler en SQL, partez d’une base vide compatible avec PostGIS. L’API continue à lire les fichiers JSON.

```sh
python exporter_sql.py charger_lot.sql
psql -v ON_ERROR_STOP=1 -f schema/registre.sql -f charger_lot.sql
```

Le schéma s’installe une seule fois et le chargeur contrôle les totaux avant de valider la transaction. Consultez la [note de validation SQL](CHANGELOG.md#validation-sql) avant la mise en production.

## Déployer avec Docker

```sh
docker build -t finess-tn:1.1.1 .
docker run --rm --read-only --cap-drop=ALL -p 127.0.0.1:8000:8000 finess-tn:1.1.1
```

À chaque push et à chaque pull request, [GitHub Actions](https://github.com/Docriadhchaker/finess-tunisie/actions/workflows/controle.yml) vérifie les empreintes de `SHA256.txt`, puis contrôle le code et le formatage avec Ruff. Pour reproduire ces deux contrôles en local, installez la version de Ruff indiquée dans le workflow et lancez `python -m ruff check .` puis `python -m ruff format --check .` à la racine du dépôt.

Les tests comparent ensuite `openapi.json` et `schema/finess.schema.json` aux contrats générés par FastAPI et Pydantic. Une fois ces contrôles réussis, la CI construit l’image Linux et vérifie le chargement des 1 607 fiches avec `/healthz`. Le conteneur utilise un compte non privilégié, sans sources brutes ni identifiants privés.

Pour héberger votre propre instance, exposez uniquement l’API et ses exports derrière HTTPS, limitez le débit et évitez de journaliser les coordonnées des requêtes de proximité. CORS autorise la lecture depuis toute origine. Conservez l’image et le lot précédents pour pouvoir revenir en arrière.

## Licences et droits

Le code est sous [licence MIT](LICENSE). La documentation originale et la compilation éditoriale du projet sont sous [CC BY 4.0](LICENSE-DATA.md). Les données tierces gardent leurs propres conditions, notamment l’ODbL 1.0 pour OpenStreetMap. Les droits de réutilisation de certains libellés et enrichissements ministériels restent à confirmer. Consultez [`SOURCES.md`](SOURCES.md) avant de redistribuer un export.

Le code et la documentation ont été élaborés avec l’aide d’outils d’IA, puis revus manuellement.
