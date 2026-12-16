# 3PR : Tableau de bord halterophilie France

![image](https://github.com/jodwd/3PR_halterodata/assets/127698154/7e2dceb7-50b4-4113-82ab-bd105ae39798)


# Infos clés
Ce projet est uniquement basé sur les données Scoresheet appartenant la FFHM. Aucune donnée n'est gérée manuellement. 

Les données sont récupérés via un script en ruby.

Ces données sont chargées dans une base de données SQL Lite (pages\dataltero.db) via un script en Python.

Chaque page utilise des requêtes qui se sourcent sur cette base SQL Lite.

Le traitement des données de ces requêtes utilise le module Python Pandas.

La visualisation des données est basée sur Plotly / Dash.

L'interface et la navigation se base sur Dash Bootstrap Components.

# Mise à jour
Actuellement la mise à jour est lancée manuellement avec un objectif de mise à jour hebdomadaire le dimanche soir ou lundi des semaines avec des compétitions.

# Pages
Athlètes : Permet d'analyser dans le détail toutes les compétitions d'un athlète ou de comparer des athlètes entre eux sur une période de temps

Club : Classement par an des athlètes d'un ou plusieurs clubs / ligues

Listings : Classement par an par catégorie d'âge, de poids et par ligue

## Mise à jour automatique quotidienne
Le workflow GitHub Actions `.github/workflows/daily_update.yml` tourne tous les jours vers 03:17 UTC, avec un second créneau de secours à 05:43 UTC (et à la demande via l'onglet Actions > "Run workflow") :
1. la branche `prod` récupère les derniers changements de `master`
2. `update/athletes_scoresheet.rb` récupère les données Scoresheet dans `haltero_data_full.csv`
3. `data_transform.py` régénère les tables parquet (et `full_haltero_db.csv`, trop gros pour être committé : il est téléchargeable dans les artefacts du run)
4. les données sont committées et poussées sur `prod`
5. Render redéploie depuis `prod` (auto-deploy)

`master` reste la version « safe », protégée, qui ne reçoit que des PR.

## 3pr_donnees.xlsm
Le classeur lit `full_haltero_db.csv` depuis la Release GitHub [`donnees`](https://github.com/jodwd/3PR_halterodata/releases/tag/donnees), republiée chaque jour par le workflow. La requête Power Query, les tableaux croisés et les segments se rafraîchissent à l'ouverture (activer le contenu si Excel le demande).
