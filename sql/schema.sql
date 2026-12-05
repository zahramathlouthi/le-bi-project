-- =====================================================================
--  Projet LE&BI — 3ème LNBI, ISG Tunis
--  Entrepôt de données : Analyse des commandes fournisseurs (dossier P3)
--  Modèle : schéma en ÉTOILE
--     Fait       : fact_commande  (grain : 1 commande = 1 ligne de Projet3.csv)
--     Dimensions : dim_date, dim_heure, dim_fournisseur, dim_adresse,
--                  dim_pays (rôle double : pays d'origine / pays de livraison)
--  + table technique : etl_historique (journal des exécutions ETL)
--
--  Exécution :  psql -U postgres -d dw_commandes -f schema.sql
--  Script ré-exécutable : il supprime puis recrée toutes les tables.
-- =====================================================================

DROP TABLE IF EXISTS fact_commande   CASCADE;
DROP TABLE IF EXISTS dim_date        CASCADE;
DROP TABLE IF EXISTS dim_heure       CASCADE;
DROP TABLE IF EXISTS dim_fournisseur CASCADE;
DROP TABLE IF EXISTS dim_adresse     CASCADE;
DROP TABLE IF EXISTS dim_pays        CASCADE;
DROP TABLE IF EXISTS etl_historique  CASCADE;

-- ---------------------------------------------------------------------
-- DIMENSION DATE  (grain : le jour)
-- Hiérarchie : decennie > annee > trimestre > mois > jour
-- ---------------------------------------------------------------------
CREATE TABLE dim_date (
    date_id        INTEGER      PRIMARY KEY,            -- clé intelligente AAAAMMJJ (ex. 20061103)
    date_complete  DATE         NOT NULL UNIQUE,
    jour           SMALLINT     NOT NULL CHECK (jour BETWEEN 1 AND 31),
    mois           SMALLINT     NOT NULL CHECK (mois BETWEEN 1 AND 12),
    nom_mois       VARCHAR(10)  NOT NULL,               -- 'Janvier' … 'Décembre'
    trimestre      SMALLINT     NOT NULL CHECK (trimestre BETWEEN 1 AND 4),
    annee          SMALLINT     NOT NULL,
    decennie       SMALLINT     NOT NULL                -- 1970, 1980, 1990, 2000
);

-- ---------------------------------------------------------------------
-- DIMENSION HEURE  (24 lignes, pré-remplie ci-dessous)
-- Hiérarchie : tranche_horaire > heure
-- ---------------------------------------------------------------------
CREATE TABLE dim_heure (
    heure_id         SMALLINT    PRIMARY KEY CHECK (heure_id BETWEEN 0 AND 23),  -- = l'heure elle-même
    tranche_horaire  VARCHAR(12) NOT NULL
                     CHECK (tranche_horaire IN ('Nuit', 'Matin', 'Après-midi', 'Soir'))
);

INSERT INTO dim_heure (heure_id, tranche_horaire)
SELECT h,
       CASE WHEN h BETWEEN 0  AND 5  THEN 'Nuit'
            WHEN h BETWEEN 6  AND 11 THEN 'Matin'
            WHEN h BETWEEN 12 AND 17 THEN 'Après-midi'
            ELSE 'Soir' END
FROM generate_series(0, 23) AS h;

-- ---------------------------------------------------------------------
-- DIMENSION FOURNISSEUR  (166 fournisseurs)
-- ---------------------------------------------------------------------
CREATE TABLE dim_fournisseur (
    fournisseur_id   SERIAL       PRIMARY KEY,           -- clé de substitution
    nom_fournisseur  VARCHAR(100) NOT NULL UNIQUE        -- clé naturelle (NomFournisseur)
);

-- ---------------------------------------------------------------------
-- DIMENSION ADRESSE  (189 adresses valides + membre 'Inconnue')
-- Dimension séparée : une adresse n'est pas liée à un fournisseur
-- (4 642 couples fournisseur/adresse différents).
-- ---------------------------------------------------------------------
CREATE TABLE dim_adresse (
    adresse_id  SERIAL       PRIMARY KEY,                -- clé de substitution
    adresse     VARCHAR(100) NOT NULL UNIQUE             -- clé naturelle (AddressFournisseur)
);

-- ---------------------------------------------------------------------
-- DIMENSION PAYS  (dimension à rôle multiple)
-- code_pays 0 = 'Inconnu' (codes source 0, 98 et 99)
-- nom_pays / continent : remplis par un référentiel pays s'il existe
-- (bonus multi-sources), sinon libellé par défaut 'Pays <code>'.
-- ---------------------------------------------------------------------
CREATE TABLE dim_pays (
    pays_id    SERIAL      PRIMARY KEY,                  -- clé de substitution
    code_pays  SMALLINT    NOT NULL UNIQUE,              -- clé naturelle (idPays / idPaysLivraison)
    nom_pays   VARCHAR(60) NOT NULL,
    continent  VARCHAR(30) NOT NULL DEFAULT 'Non renseigné'
);

-- ---------------------------------------------------------------------
-- TABLE DE FAITS
-- ---------------------------------------------------------------------
CREATE TABLE fact_commande (
    id_commande          INTEGER        PRIMARY KEY,     -- id du fichier source (dimension dégénérée, bloque les doublons)
    date_id              INTEGER        NOT NULL REFERENCES dim_date(date_id),
    heure_id             SMALLINT       NOT NULL REFERENCES dim_heure(heure_id),
    fournisseur_id       INTEGER        NOT NULL REFERENCES dim_fournisseur(fournisseur_id),
    adresse_id           INTEGER        NOT NULL REFERENCES dim_adresse(adresse_id),
    pays_origine_id      INTEGER        NOT NULL REFERENCES dim_pays(pays_id),
    pays_livraison_id    INTEGER        NOT NULL REFERENCES dim_pays(pays_id),
    -- Mesures additives
    qte                  NUMERIC(12,2)  NOT NULL CHECK (qte > 0),
    prix_commande        NUMERIC(14,4)  NOT NULL CHECK (prix_commande >= 0),
    temps_livraison_min  NUMERIC(6,2)   NOT NULL CHECK (temps_livraison_min >= 0 AND temps_livraison_min < 60),
    -- Mesure NON additive : à agréger avec AVG, ou recalculer SUM(prix_commande)/SUM(qte)
    prix_unitaire        NUMERIC(18,6)  NOT NULL CHECK (prix_unitaire >= 0)
);

CREATE INDEX idx_fact_date        ON fact_commande (date_id);
CREATE INDEX idx_fact_heure       ON fact_commande (heure_id);
CREATE INDEX idx_fact_fournisseur ON fact_commande (fournisseur_id);
CREATE INDEX idx_fact_adresse     ON fact_commande (adresse_id);
CREATE INDEX idx_fact_pays_orig   ON fact_commande (pays_origine_id);
CREATE INDEX idx_fact_pays_livr   ON fact_commande (pays_livraison_id);

-- ---------------------------------------------------------------------
-- TABLE TECHNIQUE : historique des exécutions ETL (bonus)
-- ---------------------------------------------------------------------
CREATE TABLE etl_historique (
    execution_id      SERIAL        PRIMARY KEY,
    date_debut        TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    date_fin          TIMESTAMP,
    duree_secondes    NUMERIC(10,2),
    statut            VARCHAR(20)   NOT NULL CHECK (statut IN ('EN_COURS', 'SUCCES', 'ECHEC')),
    fichiers_sources  TEXT,
    lignes_lues       INTEGER       DEFAULT 0,
    lignes_chargees   INTEGER       DEFAULT 0,
    lignes_rejetees   INTEGER       DEFAULT 0,
    message           TEXT
);

-- ---------------------------------------------------------------------
-- Métadonnées dans le catalogue PostgreSQL
-- ---------------------------------------------------------------------
COMMENT ON TABLE  fact_commande IS 'Faits : une commande fournisseur (grain = 1 ligne de Projet3.csv)';
COMMENT ON COLUMN fact_commande.qte                 IS 'Quantité commandée (Qte)';
COMMENT ON COLUMN fact_commande.prix_commande       IS 'Prix total de la commande (PrixCommande)';
COMMENT ON COLUMN fact_commande.temps_livraison_min IS 'Temps de livraison en minutes, dérivé de TempsLivraison (mm:ss)';
COMMENT ON COLUMN fact_commande.prix_unitaire       IS 'prix_commande / qte — mesure non additive';
COMMENT ON TABLE  dim_date        IS 'Dimension calendrier (grain jour), issue de DateLivraison';
COMMENT ON TABLE  dim_heure       IS 'Dimension heure de livraison (0-23) et tranche horaire';
COMMENT ON TABLE  dim_fournisseur IS 'Dimension fournisseur';
COMMENT ON TABLE  dim_adresse     IS 'Dimension adresse (indépendante du fournisseur)';
COMMENT ON TABLE  dim_pays        IS 'Dimension pays, rôle double : origine et livraison';
COMMENT ON TABLE  etl_historique  IS 'Journal technique des exécutions ETL';
