"""OLAP cube with atoti: hierarchies, measures and the four operations
(roll-up, drill-down, slice, dice). Owner: Member 2."""
import os

import pandas as pd

os.environ.setdefault("ATOTI_HIDE_EULA_MESSAGE", "True")
import atoti as tt  # noqa: E402  (import after hiding the licence banner)

# Each hierarchy lists its levels from the most general to the most detailed.
# Roll-up = move up this list, drill-down = move down.
HIERARCHIES = {
    "Temps": ["decennie", "annee", "trimestre", "mois"],
    "Heure": ["tranche", "heure"],
    "Fournisseur": ["nom_fournisseur"],
    "Pays de livraison": ["pays_livraison"],
    "Pays d'origine": ["pays_origine"],
}
LEVEL_LABELS = {
    "decennie": "Décennie", "annee": "Année", "trimestre": "Trimestre", "mois": "Mois",
    "tranche": "Tranche horaire", "heure": "Heure", "nom_fournisseur": "Fournisseur",
    "pays_livraison": "Pays de livraison", "pays_origine": "Pays d'origine",
}
MEASURES = ["Valeur totale", "Nombre de commandes", "Quantité totale",
            "Valeur moyenne", "Délai moyen (min)"]


def build_cube(orders: pd.DataFrame):
    """Start an atoti session and build the cube from the orders. Returns (session, cube).

    Takes about 25 s (atoti starts a Java server), so call it once and reuse the result.
    """
    df = orders.drop(columns=["date_complete"]).copy()
    # Levels must be text, otherwise atoti treats the numbers as measures
    for col in ["decennie", "annee", "trimestre", "heure"]:
        df[col] = df[col].astype(str)
    df["mois"] = df["mois"].astype(str).str.zfill(2)  # "01".."12" so months sort correctly
    df["trimestre"] = "T" + df["trimestre"]

    session = tt.Session.start()
    table = session.read_pandas(df, table_name="commandes", keys=["id_commande"])
    cube = session.create_cube(table, mode="manual")
    h, m = cube.hierarchies, cube.measures

    for name, levels in HIERARCHIES.items():
        h[name] = [table[level] for level in levels]

    m["Valeur totale"] = tt.agg.sum(table["prix_commande"])
    m["Nombre de commandes"] = tt.agg.count_distinct(table["id_commande"])
    m["Quantité totale"] = tt.agg.sum(table["qte"])
    m["Valeur moyenne"] = m["Valeur totale"] / m["Nombre de commandes"]
    m["Délai moyen (min)"] = tt.agg.mean(table["temps_livraison_min"])
    return session, cube


def level(cube, hierarchy: str, depth: int):
    """The level at `depth` (0 = most general) of a hierarchy."""
    return cube.levels[(hierarchy, HIERARCHIES[hierarchy][depth])]


def pivot(cube, measure: str, rows: tuple, columns: tuple | None = None,
          filters: dict | None = None) -> pd.DataFrame:
    """Run one OLAP query and return a cross table.

    rows / columns: (hierarchy, depth)  e.g. ("Temps", 1) = by year
    filters: {(hierarchy, depth): [values]}
        one value      -> SLICE (fix one member, e.g. year = 2000)
        several values -> DICE  (keep a sub-cube, e.g. 3 countries x 2 years)
    """
    levels = [level(cube, *rows)]
    if columns:
        levels.append(level(cube, *columns))

    condition = None
    for (hierarchy, depth), values in (filters or {}).items():
        if not values:
            continue
        lvl = level(cube, hierarchy, depth)
        c = (lvl == values[0]) if len(values) == 1 else lvl.isin(*values)
        condition = c if condition is None else condition & c

    kwargs = {"levels": levels}
    if condition is not None:
        kwargs["filter"] = condition
    result = cube.query(cube.measures[measure], **kwargs)
    if result.empty:
        return pd.DataFrame()

    result = pd.DataFrame(result).reset_index()
    # Keep the parent levels of the row hierarchy as context (e.g. Décennie next to Année)
    row_cols = [c for c in HIERARCHIES[rows[0]][: rows[1] + 1] if c in result.columns]
    if columns:
        col_level = HIERARCHIES[columns[0]][columns[1]]
        table = result.pivot_table(index=row_cols, columns=col_level, values=measure, aggfunc="sum")
        table.columns.name = LEVEL_LABELS[col_level]
    else:
        table = result.set_index(row_cols)[[measure]]
    table.index.names = [LEVEL_LABELS[n] for n in table.index.names]
    return table.astype(float)