# Méthodologie du registre

[Utiliser l’API](README.md) · [Consulter les décisions de l’édition](CHANGELOG.md) · [Retrouver les sources](SOURCES.md)

## Distinguer une structure, une personne morale et un site

Une structure peut changer de catégorie, partager un bâtiment avec une autre unité ou dépendre d’une nouvelle personne morale. Pour suivre ces évolutions, le registre attribue une identité à chaque objet et documente les relations entre eux.

| Classe | Objet identifié | Lien dans la fiche |
|---|---|---|
| `EG` | Établissement géographique, unité de compte du registre | `tn_finess_id` de la structure |
| `EJ` | Entité juridique responsable | `entite_juridique.id` |
| `SI` | Site géographique rattaché à une fiche | `sites[].id` après la jointure OSM |
| `UN` | Unité rattachée à une structure | L’unité porte son `tn_finess_id` et le `rattachement_id` qui désigne son parent `EG`. |

Le lien entre structure et personne morale est documenté pour 28 EPS et 2 EPA. Une nouvelle personnalité juridique reçoit une nouvelle clé `EJ`. Pour reconstituer une personne morale dissoute, il faut disposer de son dossier d’identité. Une convention CNAM constitue une relation distincte, à documenter indépendamment du statut juridique ou du rattachement.

Le modèle s’inspire des ressources [Organization](https://hl7.org/fhir/R4/organization.html) et [Location](https://hl7.org/fhir/R4/location.html) de FHIR R4. Il s’agit d’une API REST indépendante, sans implémentation d’un serveur FHIR ni homologation revendiquée.

### Préserver les identifiants

Le préfixe `TN-FINESS-` est suivi de la classe, d’un tiret et d’un UUID v4 écrit en 32 caractères hexadécimaux minuscules. [`pipeline.py`](pipeline.py) génère ce suffixe avec `uuid.uuid4().hex`. À la lecture, [`modeles.py`](modeles.py) vérifie aussi la version et la variante avec le motif `[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}`.

[`sources/identifiants.json`](sources/identifiants.json) conserve les clés déjà attribuées. Archivez-le avec chaque édition. Une correction de nom, de coordonnées ou de classement laisse la clé intacte. Lors d’une nouvelle collecte, suivez ces étapes.

1. Rattachez les rangs du nouveau fichier aux références historiques après examen des libellés et du territoire. Un rang n’a de sens que dans le fichier de son millésime.
2. Si un diffuseur réutilise une référence pour un autre établissement, créez une entrée distincte dans le registre des identités. Conservez l’association antérieure.
3. La reconstruction ordinaire s’arrête lorsqu’une clé manque. Après validation d’une nouvelle identité, l’option `--attribuer-nouveaux-ids` de `pipeline.py` ajoute les clés nouvelles à la fin du registre. Utilisez-la sur une copie de travail contenant le registre existant.

Depuis la version 1.1.1, le pipeline vérifie l’empreinte des 1 749 associations publiées en tête du registre. L’ordre à l’intérieur de ce bloc est indifférent. Gardez les ajouts après ce bloc. Si le fichier manque, si une référence apparaît deux fois ou si une association publiée a changé, restaurez le registre de l’édition précédente avant de poursuivre. Pour chaque nouvelle édition de données, comparez d’abord toutes les associations avec la publication précédente avant d’étendre le bloc protégé.

### Lire les dates et les classifications

Chaque référence juridique utilisée dans les décisions doit figurer dans `TEXTES_JURIDIQUES` de `pipeline.py`, avec la date du document et une clé de `sources/references.json`. La reconstruction s’arrête si le texte ou sa source manque. La date d’effet reste inconnue en l’absence de preuve distincte.

| Question | Champs à consulter |
|---|---|
| De quand date la ressource ou le document cité ? | `date_ressource` sur la fiche, `date_document` dans `historique` |
| Quand l’information a-t-elle été vérifiée sur pièces ? | `date_verification` sur la fiche, l’assertion ou l’entité juridique |
| À quelle période s’applique la décision ? | `debut_effet` et `fin_effet` dans `historique`, `debut` et `fin` sur l’entité juridique |
| De quand date l’objet cartographique ? | `date_objet` sur le site OSM |

La signature d’un texte, sa diffusion et l’ouverture d’un site sont des événements distincts. Une date d’effet inconnue reste `null`. C’est notamment le cas des [reclassements de Tabarka et de Nefta](CHANGELOG.md#pourquoi-le-registre-compte-31-hr).

La fiche distingue la catégorie d’origine (`categorie_source`), la catégorie de décompte (`categorie`), le type de structure (`facility_type`), la mention universitaire (`university_status`) et le statut juridique (`legal_status`). Le passage de la mention `HU` au type `CHU` pour les hôpitaux relève d’une convention du projet. Chaque fiche compte dans une seule catégorie, mais ses autres caractéristiques peuvent se recouper.

## Reconstruire une édition approuvée

Les [commandes de reconstruction](README.md#reproduire-lédition) fonctionnent hors ligne une fois les dépendances installées. La reconstruction repose sur les décisions déjà documentées. L’examen de fichiers plus récents suit une procédure séparée.

1. **Contrôler les entrées.** Le pipeline compare les empreintes des fichiers `sources/csb.json`, `sources/hc.csv` et `sources/eps.csv` à celles de [`sources/sources.json`](sources/sources.json). Il vérifie les rangs des 1 571 lignes et confronte les noms, catégories et champs territoriaux à l’annuaire historique.
2. **Reprendre les identités.** [`sources/v1.json`](sources/v1.json) est la copie figée des 1 565 fiches de départ. Les six répétitions exactes y sont déjà regroupées, avec les deux rangs d’origine dans `rangs`. Les rapprochements sémantiques retenus figurent dans [`sources/decisions.json`](sources/decisions.json). Les contacts bruts des deux CSV restent hors des réponses de l’API.
3. **Valider les résultats.** Le pipeline vérifie les clés et les effectifs, puis sépare fiches autonomes, unités, observation en revue et couche OSM. Le [schéma JSON](schema/finess.schema.json) décrit le tableau des fiches. `modeles.py` contrôle aussi la cohérence des relations, par exemple le rattachement obligatoire d’une unité.
4. **Vérifier la reproductibilité.** [`tests/test_v1.py`](tests/test_v1.py) reconstruit un lot temporaire et compare les empreintes à [`data/empreintes.json`](data/empreintes.json). Les tests couvrent aussi les anciennes clés, les décisions, les filtres, la pagination, les erreurs HTTP, les exports, les distances et la série INS. Les effectifs attendus dans le pipeline et les tests sont propres à cette édition. Toute évolution du périmètre appelle une révision explicite de ces contrôles.

## Examiner un nouveau lot

Les [commandes de collecte et d’import](README.md#examiner-de-nouvelles-sources) produisent des fichiers de travail séparés de l’édition publiée.

| Outil | Résultat et usage |
|---|---|
| [`collecte.py`](collecte.py) | Parcourt les pages des 24 gouvernorats, conserve les vues françaises et arabes sur des lignes distinctes et consigne la collecte dans `journal.json`. |
| `ingestion.py --collecte` | Enregistre les téléchargements dans des fichiers `.bin`. Le journal `collecte.json` associe chaque réponse à son URL et à son empreinte ou consigne l’erreur. |
| [`ingestion.py`](ingestion.py) avec des fichiers locaux | Lit les CSV UTF-8 ou Windows-1252, les classeurs XLS et XLSX, le JSON et le GeoJSON. Conserve les observations dans `candidats.json` et les cas à examiner dans `a_verifier.csv`. |

Pour les données géographiques, fournissez un export en WGS 84. Pour les listes CNAM, utilisez des fichiers institutionnels sans données de patients. Aucun accès privé à la CNAM n’est nécessaire. Un code présent dans un fichier d’import reste une référence de source jusqu’à vérification du conventionnement.

### Critères de rapprochement

L’import compare les nouveaux candidats entre eux et aux fiches du registre après avoir relié les points OSM en mémoire. Il harmonise les en-têtes, la casse, les accents, les signes diacritiques et certaines variantes graphiques arabes. Pour les noms, il retire aussi les préfixes usuels comme « CSB », « Centre de santé de base » ou « Hôp. Circ. ».

Une paire est soumise à vérification dès que **l’une des deux conditions** suivantes est remplie.

- **Nom et territoire.** Le gouvernorat doit être connu et commun. Si les deux délégations sont renseignées, elles doivent aussi coïncider. Le meilleur score entier `thefuzz.fuzz.ratio` entre deux noms français ou deux noms arabes doit être **strictement supérieur à 85**. Le score vaut zéro sans paire de noms comparables dans la même langue.
- **Proximité.** La distance géodésique WGS 84 entre deux positions exploitables est **strictement inférieure à 100 m**, même si les territoires divergent ou sont incomplets. Le test précède l’arrondi de `distance_m`. Le [contrôle des emprises OSM](SOURCES.md#géographie) suit des critères distincts.

### Ordre de priorité pour la revue

Le champ `score_confiance` classe les paires par ordre de priorité pour la revue. Ce score sur 100 s’obtient en arrondissant la somme des quatre contributions à l’entier le plus proche. Il ne représente pas une probabilité de doublon.

| Composante | Contribution maximale | Calcul |
|---|---:|---|
| Nom | 65 | `0.65 × score_nom` |
| Distance | 20 | `0.2 × max(0, 100 − distance_m)` sur la distance non arrondie, zéro si elle manque |
| Territoire | 10 | Gouvernorat commun connu et délégations compatibles selon la règle ci-dessus |
| Délégation | 5 | Deux délégations renseignées et identiques après normalisation |

Un candidat sans paire reste dans la revue, sans score. Deux services spécialisés proches peuvent partager un bâtiment. La proximité seule ne justifie donc aucune fusion. Une nouvelle correspondance rejoint le registre après examen et inscription d’une décision documentée.

### Distinguer une observation isolée d’un attribut en revue

Les fichiers de travail `candidats.json` et `a_verifier.csv` issus d’un nouvel import restent hors diffusion. Dans l’édition publiée, [`data/a_verifier.csv`](data/a_verifier.csv) rassemble 190 paires signalées, 27 attributs à confirmer et une observation isolée. Chaque ligne décrit un contrôle à effectuer.

Une fiche documentée reste comptée si la revue concerne un attribut ou une relation, par exemple un nom commun à deux catégories. Le lien incertain reste exclu. Lorsque l’identité même de la structure est en cause, l’observation peut être maintenue à part dans [`data/revue.json`](data/revue.json), sans fusion.

## Exploiter le schéma relationnel

[`schema/registre.sql`](schema/registre.sql) sépare personnes morales, structures, classements, rattachements, adresses, implantations, conventions, observations, assertions et séries statistiques. Le code santé du gouvernorat et les codes de délégation issus d’autres référentiels appartiennent à des nomenclatures distinctes. Un libellé de délégation non codé reste dans `delegation_brute`.

La vue `finess.annuaire` retient les périmètres `socle` et `complement`. L’[import facultatif](README.md#charger-postgresql-et-postgis-en-option) conserve également les unités et la revue dans les tables afin de préserver les liens et l’historique.
