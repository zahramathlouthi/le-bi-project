"""Dashboard data: one query that joins the fact table with its dimensions,
then filters and aggregates in pandas. Owner: Member 2."""
import pandas as pd
from sqlalchemy import create_engine

import db

# One row per order, with readable dimension values instead of keys
ORDERS_SQL = """
SELECT f.id_commande,
       d.date_complete, d.annee, d.trimestre, d.mois, d.nom_mois, d.decennie,
       h.heure_key AS heure, h.tranche,
       fo.nom_fournisseur,
       a.adresse,
       po.libelle_pays AS pays_origine,
       pl.libelle_pays AS pays_livraison,
       f.qte, f.prix_commande, f.temps_livraison_min, f.prix_unitaire
FROM fact_commande f
JOIN dim_date d         ON d.date_key = f.date_key
JOIN dim_heure h        ON h.heure_key = f.heure_key
JOIN dim_fournisseur fo ON fo.fournisseur_key = f.fournisseur_key
JOIN dim_adresse a      ON a.adresse_key = f.adresse_key
JOIN dim_pays po        ON po.pays_key = f.pays_origine_key
JOIN dim_pays pl        ON pl.pays_key = f.pays_livraison_key
"""


def get_engine(cfg: dict):
    """SQLAlchemy engine that reuses db.get_connection (pandas prefers an engine)."""
    return create_engine("postgresql+psycopg2://", creator=lambda: db.get_connection(cfg))


def load_orders(cfg: dict) -> pd.DataFrame:
    """All orders joined with their dimensions. Raises ConnectionError if the DB is unreachable."""
    with get_engine(cfg).connect() as conn:
        df = pd.read_sql(ORDERS_SQL, conn)
    numeric = ["qte", "prix_commande", "temps_livraison_min", "prix_unitaire"]
    df[numeric] = df[numeric].astype(float)
    return df


def load(filters: dict, df: pd.DataFrame) -> pd.DataFrame:
    """Keep only the orders matching the filters.

    filters keys (all optional):
      "annees": (min_year, max_year)
      "fournisseurs", "pays_livraison", "tranches": lists of values; empty = all
    """
    out = df
    if filters.get("annees"):
        lo, hi = filters["annees"]
        out = out[out["annee"].between(lo, hi)]
    for column, key in [("nom_fournisseur", "fournisseurs"),
                        ("pays_livraison", "pays_livraison"),
                        ("tranche", "tranches")]:
        if filters.get(key):
            out = out[out[column].isin(filters[key])]
    return out


def value_per_year(df: pd.DataFrame) -> pd.DataFrame:
    """Line chart data: number of orders and total value per year."""
    return (df.groupby("annee", as_index=False)
              .agg(commandes=("id_commande", "count"), valeur=("prix_commande", "sum")))


def top_suppliers(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Bar chart data: the n suppliers with the highest total order value."""
    return (df.groupby("nom_fournisseur", as_index=False)["prix_commande"].sum()
              .nlargest(n, "prix_commande"))


def kpis(df: pd.DataFrame) -> dict:
    """Headline numbers for the top of the page."""
    return {
        "commandes": len(df),
        "valeur_totale": df["prix_commande"].sum(),
        "panier_moyen": df["prix_commande"].mean() if len(df) else 0,
        "delai_moyen": df["temps_livraison_min"].mean() if len(df) else 0,
    }