# Sources et conditions de diffusion

[Retour au registre](README.md) · [Décisions du 21 décembre 2026](CHANGELOG.md) · [Méthodologie](METHODOLOGIE.md)

Pour vérifier une fiche, partez de son champ `historique`. Chaque élément renvoie au document qui étaye un nom, un classement, un statut ou un rattachement. Deux diffuseurs peuvent reprendre la même observation. Il faut donc remonter au producteur avant de considérer les sources comme indépendantes.

## Repères dans le dépôt

- **Exports bruts.** Dans `sources/`, les fichiers `csb.json`, `hc.csv` et `eps.csv` proviennent du catalogue national et `infrastructure.csv` de la série de l’INS. Pour les télécharger à nouveau, suivez les liens du catalogue et de l’INS ci-dessous et vérifiez le millésime et les empreintes.
- **Curation et arbitrages.** Conservez `decisions.json`, `identifiants.json`, `sources.json`, `references.json`, `territoires.json` et `comparaison_2023.json` avec l’édition. Une nouvelle collecte ne reconstitue pas ces choix ni les identités attribuées.
- **Résultats.** Le répertoire `data/` contient les fichiers produits pour l’édition, dont le registre, les exports, la couche géographique et les éléments de revue.

## Annuaires et nomenclatures

| Source | Utilisation dans le registre |
|---|---|
| Catalogue national du ministère de la Santé, fichiers du 6 mars 2023 pour les [CSB, PMI et salles](https://catalog.data.gov.tn/fr/dataset/centres-de-soins-de-sante-de-base-en-tunisie), les [HC](https://catalog.data.gov.tn/fr/dataset/liste-des-hopitaux-de-circonscription-en-tunisie) et les [EPS](https://catalog.data.gov.tn/fr/dataset/liste-des-etablissements-publics-de-sante-en-tunisie) | Harmonisation des libellés, répartition en catégories, regroupement de six répétitions et attribution des identifiants. Les contacts bruts restent hors des réponses de l’API. |
| Annuaires ministériels des [HR](https://santetunisie.rns.tn/fr/component/hopitauxregionaux/?idg=100&start=0) et des [EPS](https://santetunisie.rns.tn/fr/component/eps/?idg=100&start=0) | Comparaison des vues nationales et régionales pour les 58 entrées. La date de mise à jour d’une page renseigne sur la page entière, sans dater chaque fiche. |
| Portail ministériel [en français](https://www.sante.tn/fr/etablissements-publiques) et [en arabe](https://www.sante.tn/ar/etablissements-publiques) | Les libellés bilingues sont attribués au portail. Le rapprochement s’appuie sur le nom, la nature de la structure et le territoire. La position d’une ligne peut changer sans affecter l’identifiant. |
| [Carte sanitaire 2023](https://www.sante.tn/sites/default/files/2025-08/carte-sanitaire-2023_compressed.pdf#page=31), tableaux 6, 8 et 17 | Comparaison des nomenclatures de première ligne et des effectifs territoriaux. Les tableaux agrégés laissent le type individuel des CSB indéterminé. |

[`sources/sources.json`](sources/sources.json) indique les producteurs, les URL, les dates, les empreintes et les licences déclarées. Les trois notices du catalogue mentionnent `cc-by` sans préciser de version, tandis que le champ CKAN `isopen` vaut `false`.

## Classements et textes juridiques

Les pièces suivantes permettent de distinguer le classement sanitaire, la personnalité juridique et la désignation budgétaire. Les [décisions par établissement](sources/decisions.json) et les [références documentaires](sources/references.json) conservent les liens utilisés pour cette édition.

| Document | Éléments vérifiés |
|---|---|
| [Projet annuel de performance Santé 2024, ministère des Finances](https://www.finances.gov.tn/sites/default/files/2024-01/%D8%A7%D9%84%D9%85%D8%B4%D8%B1%D9%88%D8%B9%20%D8%A7%D9%84%D8%B3%D9%86%D9%88%D9%8A%20%D9%84%D9%84%D8%A3%D8%AF%D8%A7%D8%A1%20%D9%84%D9%85%D9%87%D9%85%D8%A9%20%D8%A7%D9%84%D8%B5%D8%AD%D8%A9%202024.%D9%86%D9%87%D8%A7%D8%A6%D9%8A.pdf#page=142) | Les pages 106 et 107 mentionnent des hôpitaux prioritaires. La page 142 fournit une source secondaire pour les textes de création des EPS historiques. |
| [Journal officiel du 6 février 2024](https://jort.tn/view/journal-officiel/fr/2024/020/) | Les décrets `2024-106` à `2024-109` concernent Nabeul, Médenine, Bizerte et Kairouan. |
| [JORT 57](https://lake.jort.tn/journal-officiel/fr/2024/057.pdf#page=3) | Les décrets `2024-232` à `2024-234` concernent Hencha, Kalet Snen et la clinique dentaire de Monastir. |
| [Décret 2023-295](https://jort.tn/view/journal-officiel/fr/2023/043/decret-2023-295/) | Dénomination de l’hôpital de Kasserine. |
| [Loi 2025-17 portant loi de finances pour 2026](https://jort.tn/view/journal-officiel/fr/2025/148/loi-2025-17/) | Les tableaux de la mission Santé, pages imprimées 3394 à 3398, permettent de comparer les libellés des lignes 181 à 185 et de rapprocher les lignes 186 à 216 des HR. Le niveau de soins et le nombre d’implantations doivent être établis à partir d’autres sources. |

À Kairouan, l’[appel d’offres de l’hôpital Ibn El Jazzar](https://www.marchespublics.gov.tn/fr/appels-doffres/Tender-104983) et l’[Atlas de Kairouan](https://www.mehat.gov.tn/wp-content/uploads/2024/02/AtlasKairouanFrv2.pdf#page=65) étayent le rattachement de l’unité des Aghlabites. À Béja, la [désignation conjointe de la maternité et de l’hôpital régional](https://jort.tn/view/journal-officiel/fr/2024/146/arrete-2024-12-03-ministere-economie/) fournit un indice documentaire qui reste à confirmer institutionnellement.

## Séries statistiques

L’INS diffuse la série [*Infrastructure de santé publique*](https://www.ins.tn/statistiques/122) du ministère de la Santé pour les années 2016 à 2024. La mise à jour consultée date du 11 février 2026. Les 45 valeurs de [`sources/infrastructure.csv`](sources/infrastructure.csv) concordent avec le tableau de l’INS. Conservez la date et l’attribution prévues par les [conditions de l’INS](https://ins.tn/conditions-utilisation).

## Géographie

Les géométries publiées proviennent exclusivement d’OpenStreetMap. La couche complète de points et de liens [`data/sites.geojson`](data/sites.geojson) contient 109 objets, dont 28 nœuds et 81 points intérieurs. L’API indique la méthode dans `methode`. Un point intérieur situe la structure dans son emprise, sans repérer son entrée.

**Attribution de la couche** · © [contributeurs OpenStreetMap](https://www.openstreetmap.org/copyright) · [Extrait Geofabrik](https://download.geofabrik.de/africa/tunisia.html) · [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Conservez le crédit et le lien de licence, ainsi que les conditions de partage à l’identique de la couche dérivée. Cette licence s’applique à la couche OSM indépendamment du choix de licence du code.

### Contrôle des emprises

Pour les 27 objets ajoutés aux 82 points antérieurs, l’audit a interprété les colonnes `X` et `Y` d’[AGEOS](https://www.arcgis.com/home/item.html?id=445b6989de9c419b971fa8c0ca312ebe) selon l’hypothèse WGS 84 / UTM 32N. Les points de contrôle devaient se trouver dans la même délégation selon les [limites INS diffusées par HDX](https://data.humdata.org/dataset/cod-ab-tun), à 100 m au plus de l’emprise et à au moins 50 m de la limite administrative.

Ces coordonnées servent au contrôle interne. La [recherche de paires à vérifier](METHODOLOGIE.md#critères-de-rapprochement) applique un seuil distinct sur la distance entre deux points.

## Réutilisation

Le code relève de la [licence MIT](LICENSE). La [CC BY 4.0](LICENSE-DATA.md) couvre la documentation originale et la compilation éditoriale du projet, à l’exclusion des sources tierces. L’accès public à un annuaire ne suffit pas à établir les droits de redistribution des contenus dérivés. Ceux des annuaires Web et du portail ministériel restent à confirmer, en particulier pour les libellés bilingues.

Conservez les provenances et les transformations lors d’un export. Réservez les dossiers de collecte et les fichiers de revue au contrôle qualité. Les rattachements de soins, les conventions CNAM et les relations financières demandent chacun une preuve spécifique.
