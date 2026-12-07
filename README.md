# LE&BI Project – Analyse des commandes fournisseurs (ISG Tunis, 3ème LNBI)

Solution BI de bout en bout sur le dossier **P3** (commandes fournisseurs, 1970–2007) :
entrepôt de données PostgreSQL (schéma en étoile) + ETL avec **pygrametl** + tableau de bord
**Plotly** + analyse **OLAP** + prévision (**ML**), pilotés depuis une interface **Streamlit**
utilisable sans écrire de code.

## Équipe

| Membre | Rôle | Fichiers |
|---|---|---|
| Membre 1 | Data pipeline | `sql/schema.sql`, `db.py`, `etl.py`, pages 1, 2, 3, 7, README, assemblage du rapport |
| Membre 2 | Analytics | `dashboard.py`, `olap.py`, `ml.py`, pages 4, 5, 6, vidéo |

## Prérequis

- Python 3.10 ou plus récent
- PostgreSQL 14 ou plus récent (avec pgAdmin)
- Le fichier source `Projet3.csv` (dossier P3 du lien DATA du cours)

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux : source .venv/bin/activate)
pip install -r requirements.txt
```

> Si PowerShell refuse `activate` (« execution policy »), exécutez une fois :
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## Création de l'entrepôt de données

1. Dans pgAdmin, créez une base nommée **`dw_commandes`**.
2. Ouvrez *Tools → Query Tool* sur cette base, chargez `sql/schema.sql` et exécutez-le (F5).
   Il crée 7 tables : `dim_date`, `dim_heure` (pré-remplie, 24 lignes), `dim_fournisseur`,
   `dim_adresse`, `dim_pays`, `fact_commande` et `etl_historique`.

   En ligne de commande : `psql -U postgres -d dw_commandes -f sql/schema.sql`

## Données sources

Copiez `Projet3.csv` dans le dossier **`data/`**.
Optionnel (2e source) : un fichier `data/pays.csv` avec les colonnes
`code_pays;nom_pays` donne leurs noms aux codes pays (colonne `libelle_pays`).

Le dossier `data/` n'est pas envoyé sur GitHub (voir `.gitignore`).

## Lancement

```bash
python -m streamlit run app.py
```

L'application s'ouvre sur <http://localhost:8501>.

> Sous Windows, utilisez bien `python -m streamlit` : le lanceur `streamlit.exe`
> peut être bloqué par la politique de sécurité de Windows.

## Utilisation (dans l'ordre)

1. **Configuration** : saisissez les paramètres PostgreSQL puis *Tester la connexion*.
   En cas de succès, ils sont enregistrés dans `config.json` (non versionné).
2. **Sources** : choisissez les fichiers ; aperçu des 10 premières lignes, nombre de lignes et de colonnes.
3. **ETL** : *Lancer l'ETL* charge les dimensions puis la table des faits ;
   barre de progression, journal, lignes rejetées, historique des exécutions et export CSV/Excel.
4. **Dashboard** : graphiques filtrables (période, fournisseur, pays…).
5. **OLAP** : choix de la mesure et des niveaux, roll-up, drill-down, slice, dice.
6. **Forecast** : entraînement du modèle et graphique valeurs réelles / prévues.
7. **Run all** : enchaîne test de connexion → ETL → actualisation du tableau de bord en un clic.

## Règles de nettoyage appliquées par l'ETL

| Problème dans Projet3.csv | Traitement |
|---|---|
| Ligne entièrement vide | Rejetée |
| Commande en double (même `id`) | Rejetée (première occurrence conservée) |
| Adresse `unknown` / `talend@apres91` | Remplacée par `Inconnue` |
| Code pays 0, 98 ou 99 (les autres vont de 1 à 50) | Code 0 `Inconnu` |
| `TempsLivraison` au format `mm:ss.0` | Converti en minutes (26:40 → 26,67) |
| `TempsLivraison` au format date (`2006-02-29 06:41:36`) | Seule la partie mm:ss (41:36) est conservée |
| Date, quantité ou prix invalide | Rejetée avec le motif dans le journal |

Résultat sur Projet3.csv : 5 002 lignes lues, 2 rejetées, 5 000 commandes chargées.

## Structure du projet

```
app.py              Page d'accueil (point d'entrée Streamlit)
db.py               Connexion PostgreSQL, messages d'erreur clairs   (Membre 1)
etl.py              ETL pygrametl : dimensions puis faits            (Membre 1)
dashboard.py        Requêtes et graphiques du tableau de bord        (Membre 2)
olap.py             Cube et opérations OLAP                          (Membre 2)
ml.py               Modèle de prévision                              (Membre 2)
pages/              Une page Streamlit par fichier
sql/schema.sql      Création de l'entrepôt (schéma en étoile)
config.example.json Modèle de configuration (copié en config.json)
data/               Fichiers sources (non versionnés)
report/             Rapport et captures d'écran
```

## Workflow Git

- `main` ne contient que du code fonctionnel et fusionné.
- Membre 1 travaille sur `feat/pipeline`, Membre 2 sur `feat/analytics`.
- Avant de commencer : `git pull`, puis `git merge origin/main` dans votre branche.
- Fusion dans `main` à chaque point de synchronisation (dimanche soir, lundi soir, mardi 14 h).
- Ne jamais renommer une table ou une colonne de `sql/schema.sql` sans prévenir l'autre membre.

Deadline : **mardi 8 décembre, 20 h** (objectif : dépôt à 17 h).
