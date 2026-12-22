# Contribuer à FINESS Tunisie

## Signaler une erreur ou proposer une source

Un compte GitHub suffit pour [ouvrir un signalement](https://github.com/Docriadhchaker/finess-tunisie/issues/new/choose). Vous pouvez écrire en français ou en arabe, sans installer le projet. Si [un signalement existe déjà](https://github.com/Docriadhchaker/finess-tunisie/issues), ajoutez-y vos éléments.

| Votre proposition | Éléments utiles |
|---|---|
| [Corriger un nom, une catégorie ou un rattachement](https://github.com/Docriadhchaker/finess-tunisie/issues/new?template=fiche.yml) | Indiquez la fiche, la valeur actuelle, la correction et le document qui l’étaye. |
| [Proposer une position GPS](https://github.com/Docriadhchaker/finess-tunisie/issues/new?template=gps.yml) | Précisez la latitude, la longitude, le point repéré, la méthode et la date du relevé. |
| [Proposer une source ou des structures manquantes](https://github.com/Docriadhchaker/finess-tunisie/issues/new?template=source.yml) | Décrivez le producteur, le territoire, la période, les colonnes et les droits de réutilisation connus. |
| [Signaler un problème technique](https://github.com/Docriadhchaker/finess-tunisie/issues/new?template=bug.yml) | Donnez une requête ou une commande reproductible, le résultat obtenu et celui attendu. |

Pour désigner une fiche, copiez sa `reference` ou son `tn_finess_id` depuis [l’API](https://finess-tunisie.vercel.app/docs). Par exemple, [Tabarka](https://finess-tunisie.vercel.app/etablissements/HC-0060) conserve la référence `HC-0060` après son reclassement. Si vous ne trouvez pas la fiche, précisez le nom, le gouvernorat et la délégation.

**Les échanges et les pièces jointes sont publics.** Ne publiez aucune donnée de patient, coordonnée personnelle, clé d’accès ou pièce confidentielle. Si les droits de diffusion sont incertains, donnez la référence du document ou le lien vers sa notice publique et gardez le fichier hors du dépôt. Consultez les [conditions par source](SOURCES.md) et les [licences des données](LICENSE-DATA.md). Le [code est sous licence MIT](LICENSE).

### Après le signalement

Chaque proposition passe par une vérification humaine de la source, du territoire et de l’identité de la structure. Une proximité géographique peut signaler deux services dans le même bâtiment. Elle ne suffit pas à les fusionner.

Vous pouvez aussi examiner [les rapprochements en attente](data/a_verifier.csv) et citer les références concernées dans un signalement. La [méthodologie](METHODOLOGIE.md) explique la revue et les [décisions documentées](sources/decisions.json). Une correction conserve les identifiants existants. Les cas incertains restent en revue.

## Proposer une modification du code ou de la documentation

[Créez une copie du dépôt sur GitHub](https://github.com/Docriadhchaker/finess-tunisie/fork), clonez-la et ouvrez une branche de travail. À la racine du projet, créez un environnement virtuel avec Python 3.11 et `python -m venv .venv`. Activez-le avec `. .venv/bin/activate` sous Linux ou macOS, ou `.\.venv\Scripts\Activate.ps1` sous PowerShell.

### Installer les dépendances et vérifier le code

```sh
python -m pip install -r requirements-pipeline.txt ruff==0.17.8
```

Limitez les changements au sujet annoncé. Pour une correction de code, ajoutez un test qui reproduit le problème. Si le contrat de l’API change, régénérez `openapi.json` avec `python -m outils.openapi`. Vérifiez ensuite le code, le formatage et le comportement du registre.

```sh
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
```

### Actualiser les empreintes et ouvrir une demande de fusion

Le manifeste `SHA256.txt` recense les empreintes de tous les autres fichiers suivis, documentation comprise. Ajoutez explicitement à Git les fichiers concernés, y compris les nouveaux, puis actualisez le manifeste. Adaptez la première commande à votre modification.

```sh
git add -- README.md
python outils/empreintes.py --mettre-a-jour
python outils/empreintes.py
git add -- SHA256.txt
git diff --cached
```

Pour une contribution au code ou à la documentation, laissez `data/` et `sources/` intacts. Si le contrôle signale une différence dans ces dossiers, examinez son origine avant de poursuivre. Ne recréez jamais [le registre des identifiants](sources/identifiants.json) pour faire passer un test.

Après relecture, enregistrez vos modifications dans un commit, publiez votre branche sur votre copie et ouvrez une demande de fusion (*pull request*) vers `main`. Précisez ce que vous avez testé.
