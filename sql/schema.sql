-- LE&BI data warehouse - star schema (agreed by both members, do not rename)
DROP TABLE IF EXISTS fact_commande, dim_date, dim_heure, dim_fournisseur, dim_adresse, dim_pays;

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

CREATE TABLE dim_heure (
    heure_key      SMALLINT PRIMARY KEY,     -- 0..23
    tranche        VARCHAR(12) NOT NULL      -- Nuit, Matin, Après-midi, Soir
);

CREATE TABLE dim_fournisseur (
    fournisseur_key  INTEGER PRIMARY KEY,
    nom_fournisseur  VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE dim_adresse (
    adresse_key    INTEGER PRIMARY KEY,
    adresse        VARCHAR(150) NOT NULL UNIQUE   -- 'Inconnue' for bad values
);

CREATE TABLE dim_pays (
    pays_key       INTEGER PRIMARY KEY,
    code_pays      SMALLINT NOT NULL UNIQUE,      -- 0 = unknown
    libelle_pays   VARCHAR(50) NOT NULL
);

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
    prix_unitaire        NUMERIC(14,4)
);