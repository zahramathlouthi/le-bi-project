-- LE&BI data warehouse - star schema (agreed by both members, do not rename)
-- Projet LE&BI — 3ème LNBI, ISG Tunis — Analyse des commandes fournisseurs (dossier P3)
-- Fait : fact_commande (grain : 1 commande = 1 ligne de Projet3.csv)
-- Dimensions : dim_date, dim_heure, dim_fournisseur, dim_adresse, dim_pays (rôle double)
-- + etl_historique (journal technique des exécutions ETL)
-- Script ré-exécutable : psql -U postgres -d dw_commandes -f sql/schema.sql

DROP TABLE IF EXISTS fact_commande, dim_date, dim_heure, dim_fournisseur, dim_adresse, dim_pays,
                     etl_historique CASCADE;

-- Dimension date (grain jour) — hiérarchie : decennie > annee > trimestre > mois > jour
CREATE TABLE dim_date (
    date_key       INTEGER PRIMARY KEY,      -- yyyymmdd, e.g. 20061103
    date_complete  DATE NOT NULL,
    jour           SMALLINT NOT NULL,
    mois           SMALLINT NOT NULL,
    nom_mois       VARCHAR(12) NOT NULL,
    trimestre      SMALLINT NOT NULL,
    annee          SMALLINT NOT NULL,
    decennie       SMALLINT NOT NULL         -- 1970, 1980, ...
);

-- Dimension heure — hiérarchie : tranche > heure
CREATE TABLE dim_heure (
    heure_key      SMALLINT PRIMARY KEY,     -- 0..23
    tranche        VARCHAR(12) NOT NULL      -- Nuit, Matin, Après-midi, Soir
);

-- Dimension fournisseur
CREATE TABLE dim_fournisseur (
    fournisseur_key  INTEGER PRIMARY KEY,
    nom_fournisseur  VARCHAR(100) NOT NULL UNIQUE
);

-- Dimension adresse (indépendante du fournisseur : 4 642 couples fournisseur/adresse)
CREATE TABLE dim_adresse (
    adresse_key    INTEGER PRIMARY KEY,
    adresse        VARCHAR(150) NOT NULL UNIQUE   -- 'Inconnue' for bad values
);

-- Dimension pays, à rôle double (origine / livraison)
CREATE TABLE dim_pays (
    pays_key       INTEGER PRIMARY KEY,
    code_pays      SMALLINT NOT NULL UNIQUE,      -- 0 = unknown (source codes 0, 98, 99)
    libelle_pays   VARCHAR(50) NOT NULL
);

-- Table de faits
CREATE TABLE fact_commande (
    id_commande          INTEGER PRIMARY KEY,
    date_key             INTEGER  NOT NULL REFERENCES dim_date(date_key),
    heure_key            SMALLINT NOT NULL REFERENCES dim_heure(heure_key),
    fournisseur_key      INTEGER  NOT NULL REFERENCES dim_fournisseur(fournisseur_key),
    adresse_key          INTEGER  NOT NULL REFERENCES dim_adresse(adresse_key),
    pays_origine_key     INTEGER  NOT NULL REFERENCES dim_pays(pays_key),
    pays_livraison_key   INTEGER  NOT NULL REFERENCES dim_pays(pays_key),
    qte                  NUMERIC(12,2),
    prix_commande        NUMERIC(14,4),
    temps_livraison_min  NUMERIC(8,2),
    prix_unitaire        NUMERIC(14,4)       -- non additive: use AVG or SUM(prix_commande)/SUM(qte)
);

-- ---------------------------------------------------------------------
-- Additions (no renaming): pre-filled hours + ETL run history
-- ---------------------------------------------------------------------
INSERT INTO dim_heure (heure_key, tranche)
SELECT h,
       CASE WHEN h BETWEEN 0  AND 5  THEN 'Nuit'
            WHEN h BETWEEN 6  AND 11 THEN 'Matin'
            WHEN h BETWEEN 12 AND 17 THEN 'Après-midi'
            ELSE 'Soir' END
FROM generate_series(0, 23) AS h;

CREATE TABLE etl_historique (
    execution_id      SERIAL        PRIMARY KEY,
    date_debut        TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    date_fin          TIMESTAMP,
    duree_secondes    NUMERIC(10,2),
    statut            VARCHAR(20)   NOT NULL,     -- EN_COURS, SUCCES, ECHEC
    fichiers_sources  TEXT,
    lignes_lues       INTEGER       DEFAULT 0,
    lignes_chargees   INTEGER       DEFAULT 0,
    lignes_rejetees   INTEGER       DEFAULT 0,
    message           TEXT
);

CREATE INDEX idx_fact_date        ON fact_commande (date_key);
CREATE INDEX idx_fact_fournisseur ON fact_commande (fournisseur_key);
CREATE INDEX idx_fact_pays_orig   ON fact_commande (pays_origine_key);
CREATE INDEX idx_fact_pays_livr   ON fact_commande (pays_livraison_key);
