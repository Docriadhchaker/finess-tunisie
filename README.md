# FINESS Tunisie · API 1.1.0

Référentiel documentaire indépendant des structures sanitaires en Tunisie. Les identifiants TN-FINESS sont propres à ce projet. Ils ne constituent ni un identifiant administratif tunisien ni une immatriculation FINESS française.

**Édition du 21 décembre 2026.** Les sources couvrent plusieurs dates. La vérification est documentaire. L’ouverture, la disponibilité des spécialités et l’accès aux urgences sont inconnus. Les distances mesurent la séparation géographique de sites référencés et ne permettent pas de choisir une destination de soins.

## Lancer en local

Python 3.11, sans secret ni service externe. Depuis ce répertoire, dans un environnement virtuel actif, installer puis démarrer.

~~~sh
python -m pip install -r requirements.txt
python -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
~~~

Ouvrir [Swagger UI](http://127.0.0.1:8000/docs), [OpenAPI](http://127.0.0.1:8000/openapi.json) ou la [sonde](http://127.0.0.1:8000/healthz). Les données et les routes fonctionnent hors ligne. Le navigateur accède au CDN de Swagger pour afficher /docs.

## Lire le registre

| Appel GET | Interprétation |
|---|---|
| /etablissements | Tous les types. 1 607 fiches, pages de 25, limite 100 |
| /etablissements?categorie=HR&gouvernorat=21 | Hôpitaux régionaux du gouvernorat de Nabeul |
| /etablissements?gouvernorat=Ariana&delegation=La%20Soukra&categorie=CSB&statut=inconnu | Filtre territorial sur la délégation source |
| /etablissements?categorie=EPS | 28 fiches avec statut EPS documenté, dont 18 hôpitaux classés CHU dans la projection |
| /etablissements?categorie=CHU | Type de structure, sous-ensemble des EPS de cette édition |
| /etablissements/{tn_finess_id} | Détail, provenance, historique, sites, rattachements, entité juridique si documentée |
| /etablissements/HC-0060 | Ancienne référence de Tabarka, classé HR, identifiant conservé |
| /entites/{ej_id} | Entité et liens vers les structures |
| /unites | Maternité de Béja et unité des Aghlabites, avec leur rattachement |
| /etablissements/proximite?lat=36.8&lon=10.16&rayon_km=5 | Distance géodésique WGS 84, en km. Rayon strictement positif, au plus 500 |
| /stats?gouvernorat=تونس | Comptes par catégorie, gouvernorat et type sur les fiches retenues |
| /v1/statistiques?annee=2024 | Série ministérielle diffusée par l’INS. Les 45 valeurs du CSV concordent avec son tableau |
| /v1/meta | Millésimes, sources, limites et attributions |
| /v1/gouvernorats | Les 24 gouvernorats, codes de santé et libellés éditoriaux arabes |
| /v1/sites.geojson | Les 109 objets de la couche OSM et les identifiants de liaison |
| /v1/exports/fiches.csv et /v1/exports/fiches.json | Export documentaire sans ajout des géométries OSM |

La variante /v1/etablissements conserve le périmètre socle de la première API, porté à 1 264 fiches. Les filtres PMI et SALLE sélectionnent automatiquement le complément de 343 fiches. Utiliser perimetre=tous pour comparer avec /etablissements. La variante /v1/stats utilise toutes les catégories par défaut. Le paramètre q cherche les termes dans les noms, alias, adresses, références et codes. Les noms arabes sont facultatifs. Les recherches des libellés OSM se font dans /v1/sites.geojson?q=… . Le gouvernorat accepte son code santé ou son nom français ou arabe. Une délégation absente ne passe pas un filtre de délégation.

Les statuts sont actif, ferme, en_renovation, inconnu. Toutes les fiches de cette édition sont à inconnu. Un niveau de CSB absent ne devient jamais 1 par défaut. Le champ care_level est la ligne de soins et niveau_csb le type I à IV. Les valeurs null signifient « information non établie ». Les filtres legal_status, niveau_csb, care_level, avec_gps, code_postal, page et limite figurent dans le contrat. Erreurs 400 ou 422 sur les filtres invalides, 404 pour un identifiant inconnu. Les anciennes clés et références restent acceptées en lecture. Les six classes de décompte sont disjointes. Les effectifs par type et par statut se recoupent.

## Ce qui change

- Les 36 entrées de l’ancien annuaire régional sont tracées dans sources/decisions.json. La projection retient 29 HR, 5 hôpitaux universitaires au statut EPS et 2 unités. Le centre de maternité est associé à l’hôpital de Béja sur preuve documentaire. Les Aghlabites sont rattachés à Ibn El Jazzar. Aucune fusion des sites n’a été effectuée.
- Tabarka et Nefta conservent les deux anciennes fiches HC et passent en HR. Leurs noms figurent au programme de performance 2024 et aux lignes 193 et 208 du budget 2026. Le passage au statut HR n’est pas daté arbitrairement. Les 31 HR retenus ont chacun un rapprochement avec une ligne distincte du budget 2026, de 186 à 216. Le budget n’établit pas à lui seul une catégorie de soins.
- Sur les 22 entrées de l’annuaire EPS, 19 correspondent aux fiches historiques, y compris l’Institut national de neurologie et Mongi Ben Hamida. Trois s’ajoutent, l’Institut Pasteur, le centre de traumatologie et des grands brûlés et le complexe sanitaire de Djebel Oust. Les cinq anciens HR de Mahdia, Nabeul, Médenine, Bizerte et Kairouan et la clinique dentaire de Monastir portent le nombre de statuts EPS documentés à 28. Ce chiffre ne représente pas un total officiel de tous les EPS tunisiens. Les hôpitaux militaires sont hors périmètre.
- Les cinq ajouts de circonscription sont Hencha, Kalet Snen, Sers, Joumine et Chrarda. Le portail de la Santé les classe HC, les lignes 181 à 185 de la loi de finances 2026 les qualifient de régionaux. Les deux premiers disposent aussi de décrets de création comme HC et EPA. Le classement sanitaire est retenu avec un avertissement. L’hôpital d’El Hamma a également un libellé divergent dans un document de performance.
- HC-0070 est consultable en revue. Le lien possible avec HC-0097 à Kalaâ Kébira reste indécis. La seconde fiche a un nom distinctif attesté et une ligne budgétaire. Aucun contact ou point n’a été transféré.
- Bilan de migration, 1 565 fiches antérieures, 43 nouvelles fiches autonomes et 1 ancienne observation isolée. Les 2 unités sont conservées hors agrégats. Les 1 093 CSB, 112 PMI et 231 salles restent séparés. La Carte sanitaire 2023 inclut notamment 92 PMI dans son total de 2 102 CSSB. Les 2 104 de 2024 sont un autre millésime. Les recoupements ne mesurent pas l’exhaustivité nationale.

## Identités et schémas

**Les clés sont attribuées une seule fois**, sous la forme TN-FINESS-<classe>-<UUID v4 hexadécimal>. EG désigne la fiche de structure géographique, EJ la personne morale, SI le site, UN une unité. sources/identifiants.json conserve les clés affectées. Sauvegarder ce fichier avec chaque version. Une correction de nom, de coordonnées ou de classement ne modifie jamais la clé. Une nouvelle personnalité juridique reçoit une nouvelle EJ. Les anciennes personnes morales dissoutes ne sont pas reconstruites sans dossier d’identité. Le lien EJ vers EG est documenté pour 28 EPS et 2 EPA. Le conventionnement CNAM est une relation distincte et demeure inconnu.

Un rang de fichier est une preuve propre à un millésime. Les références historiques sont gelées. Lors d’une nouvelle collecte, faire correspondre les nouveaux rangs à ces références avant toute mise à jour. Si la même référence est réutilisée pour un autre établissement, créer une nouvelle ancre de registre. La commande normale refuse les clés absentes. Après approbation d’une nouvelle ancre dans une copie de travail, l’option --attribuer-nouveaux-ids alloue seulement les identifiants manquants. Ne jamais régénérer le registre entier.

- schema/finess.schema.json valide le tableau des fiches. modeles.py vérifie aussi les relations métier.
- schema/registre.sql sépare personnes morales, rattachements, adresses, implantations, conventions, assertions, observations et séries. Le code de gouvernorat santé et les codes de délégation d’autres systèmes sont des espaces de noms distincts. Un libellé de délégation non codé reste dans delegation_brute.
- Les concepts sont inspirés de [FHIR R4 Organization](https://hl7.org/fhir/R4/organization.html) et [Location](https://hl7.org/fhir/R4/location.html). Ce service REST n’implémente pas un serveur FHIR et ne revendique aucune homologation.
- La dernière vérification documentaire, la date de la source et la validité juridique ont des champs différents. Une date de signature ne suffit pas à déduire l’ouverture d’un site. Les codes HU sont des observations de portail. Le classement CHU des hôpitaux portant ce libellé est une convention de la projection. Les instituts et centres spécialisés conservent leur propre type.

## Reproduction et import

Dans un environnement de développement Python 3.11, installer les dépendances, lancer les contrôles et reconstruire le lot.

~~~sh
python -m pip install -r requirements-pipeline.txt
python -m pytest -q
python pipeline.py --sortie lot_verifie
~~~

La première construction est hors ligne. Le script lit les 1 571 lignes JSON et CSV du catalogue, contrôle leurs empreintes et leurs rangs, rejoue les six répétitions exactes et les décisions versionnées, puis valide les clés et les comptes. Les données de départ v1.json et les rapprochements sémantiques sont figés. Les contacts bruts des deux CSV d’entrée ne figurent jamais dans les réponses. L’export JSON de référence garde les tableaux sites vides. L’API les remplit depuis la couche OSM distincte lors du chargement. Les références croisées figurent dans properties.tn_finess_id.

~~~sh
python collecte.py recollecte_regions
python ingestion.py --collecte --sortie recollecte_sources
python ingestion.py "entree.xlsx" "points.geojson" "conventionnes.csv" --sortie imports_01
~~~

La première commande pagine les vues françaises et arabes des 24 gouvernorats et conserve les langues sur des lignes distinctes. La deuxième télécharge les ressources du catalogue, le tableau INS et les pages ministérielles référencées dans les décisions, avec journal. Les fichiers .bin portent leur URL dans collecte.json. Les nouveaux lots restent séparés. Les données OSM peuvent être fournies sous forme d’export WGS 84, et les listes CNAM sous forme de fichiers institutionnels sans données de patients. Aucun accès CNAM privé n’est nécessaire. Les liens existants ne présument aucune convention.

La troisième commande accepte les CSV UTF-8 ou Windows-1252, XLS, XLSX, JSON et GeoJSON. Les candidats sont comparés entre eux et au registre. Les fichiers candidats.json et a_verifier.csv restent hors diffusion. Le blocage utilise le gouvernorat et, si disponibles des deux côtés, les délégations. Les noms FR et AR sont comparés dans leur langue après normalisation. Un score entier thefuzz supérieur à 85 ou une distance géodésique inférieure à 100 m déclenche une revue, y compris entre territoires pour la distance. Le score de priorité sur 100 additionne 65 % du score de nom, au plus 20 points pour la proximité, 10 pour le territoire et 5 pour la délégation. Ce score n’est pas une probabilité. Une distance faible entre deux établissements spécialisés ne justifie pas leur fusion.

Les correspondances nouvelles n’entrent dans clean_finess_tn.json qu’après inscription d’une décision documentée. Les seuils de contrôle de pipeline.py et les tests sont ceux de l’édition. Les ajuster explicitement pour changer le périmètre. Le fichier data/a_verifier.csv contient des paires et des attributs à examiner, dont des noms communs entre catégories distinctes. Les liens incertains sont exclus du registre. Des fiches documentées peuvent figurer dans la revue d’un attribut ou d’une relation.

## PostgreSQL et PostGIS facultatifs

L’API livrée sert les fichiers JSON. L’import SQL facultatif s’effectue dans une base vide préparée pour PostGIS. Il ne modifie pas le moteur utilisé par l’API.

~~~sh
python exporter_sql.py charger_lot.sql
psql -v ON_ERROR_STOP=1 -f schema/registre.sql -f charger_lot.sql
~~~

Le chargeur contrôle les totaux avant validation de sa transaction. Une seconde exécution sur le même schéma doit échouer. Le test local a utilisé PostgreSQL embarqué dans PGlite et son extension PostGIS expérimentale. Tester le déploiement sur l’instance PostgreSQL cible avant la bascule.

## Déploiement et droits

~~~sh
docker build -t finess-tn:1.1.0 .
docker run --rm --read-only --cap-drop=ALL -p 127.0.0.1:8000:8000 finess-tn:1.1.0
~~~

Le conteneur exécute un utilisateur non privilégié. Il ne contient ni originaux de collecte ni identifiants privés. [GitHub Actions](https://github.com/Docriadhchaker/finess-tunisie/actions/workflows/controle.yml) exécute les tests, construit l’image Linux et vérifie que `/healthz` confirme le chargement des 1 607 fiches. Le dépôt ne fournit aucun hébergement public de l’API. Installer derrière HTTPS, limiter les requêtes, contrôler les dépendances et éviter les journaux de requêtes de proximité. Le cache de proximité est désactivé. La lecture publique autorise CORS. Pour revenir en arrière, conserver l’image et le lot précédents.

Voir [SOURCES.md](SOURCES.md) pour les dates et les conditions de redistribution. Les droits de réutilisation de certains enrichissements ministériels restent à confirmer, en particulier pour les libellés bilingues. Le propriétaire du projet n’a pas encore choisi de licence pour le code. Lors du déploiement, n’exposer que le serveur et les exports prévus. Les fichiers de revue sont destinés au contrôle qualité.
