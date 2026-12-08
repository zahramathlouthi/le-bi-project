"""OLAP page: pick a measure and levels, then roll-up, drill-down, slice and dice.
The cross table updates after every operation. Owner: Member 2."""
import plotly.express as px
import streamlit as st

import dashboard
import db
import olap
import style

style.page_header("Analyse OLAP", "Explorez le cube : changez de niveau, découpez, filtrez.")


@st.cache_data(show_spinner="Chargement des commandes…")
def get_orders(cfg):
    """Read the warehouse once. The ETL and Run-all pages clear this cache after a load."""
    return dashboard.load_orders(cfg)


@st.cache_resource(max_entries=1, show_spinner="Démarrage du moteur OLAP atoti (environ 30 secondes)…")
def get_cube(fingerprint, _orders):
    """Build the cube once per version of the data and keep it in memory between visits.

    `fingerprint` changes when the ETL reloads the warehouse, so a new cube is built;
    max_entries=1 drops the old one. The leading _ tells Streamlit not to hash the orders.
    """
    return olap.build_cube(_orders)


try:
    orders = get_orders(db.load_config())
except ConnectionError as e:
    st.error(f"Impossible de lire l'entrepôt de données. {e}", icon=":material/error:")
    st.stop()

if orders.empty:
    st.warning("L'entrepôt est vide. Lancez l'ETL depuis la page ETL.", icon=":material/info:")
    st.stop()

fingerprint = (len(orders), round(float(orders["prix_commande"].sum()), 2))
try:
    session, cube = get_cube(fingerprint, orders)
except Exception as e:  # atoti/Java failed to start
    st.error(f"Le moteur OLAP n'a pas pu démarrer : {e}", icon=":material/error:")
    st.stop()

names = list(olap.HIERARCHIES)
label = olap.LEVEL_LABELS

# 1. What to analyse
with st.container(border=True):
    style.card_title("1 · Construire la vue", "Choisissez la mesure et les axes du tableau croisé")
    c1, c2, c3 = st.columns(3)
    measure = c1.selectbox("Mesure", olap.MEASURES)
    row_h = c2.selectbox("Axe des lignes", names)
    col_choice = c3.selectbox("Axe des colonnes (optionnel)", ["Aucun"] + [n for n in names if n != row_h])

    # Current depth of the row hierarchy, remembered between reruns; reset when the axis changes
    if st.session_state.get("olap_axis") != row_h:
        st.session_state.olap_axis, st.session_state.olap_depth = row_h, 0
        st.session_state.olap_last = f"Nouvel axe : {row_h}"
    depth = st.session_state.olap_depth
    levels = olap.HIERARCHIES[row_h]

    b1, b2, path = st.columns([1, 1, 4], vertical_alignment="center")
    if b1.button("Roll-up", icon=":material/arrow_upward:", disabled=depth == 0, width="stretch"):
        st.session_state.olap_depth -= 1
        st.session_state.olap_last = f"Roll-up : {label[levels[depth]]} → {label[levels[depth - 1]]}"
        st.rerun()
    if b2.button("Drill-down", icon=":material/arrow_downward:",
                 disabled=depth == len(levels) - 1, width="stretch"):
        st.session_state.olap_depth += 1
        st.session_state.olap_last = f"Drill-down : {label[levels[depth]]} → {label[levels[depth + 1]]}"
        st.rerun()
    path.markdown(" › ".join(f"**{label[lv]}**" if i == depth else label[lv]
                             for i, lv in enumerate(levels)))

# 2. Slice and dice
with st.container(border=True):
    style.card_title("2 · Slice & dice",
                     "Une seule valeur = slice (une tranche du cube). Plusieurs valeurs = dice (un sous-cube).")
    f1, f2, f3 = st.columns(3)
    years = f1.multiselect("Année", sorted(orders["annee"].astype(str).unique()), placeholder="Toutes")
    countries = f2.multiselect("Pays de livraison", sorted(orders["pays_livraison"].unique()),
                               placeholder="Tous")
    slots = f3.multiselect("Tranche horaire", ["Nuit", "Matin", "Après-midi", "Soir"],
                           placeholder="Toutes")

filters = {("Temps", 1): years, ("Pays de livraison", 0): countries, ("Heure", 0): slots}
active = {k: v for k, v in filters.items() if v}
if len(active) == 1 and len(next(iter(active.values()))) == 1:
    operation = "Slice"
elif active:
    operation = "Dice"
else:
    operation = None

# 3. Result
columns = (col_choice, 0) if col_choice != "Aucun" else None
table = olap.pivot(cube, measure, (row_h, depth), columns, filters)

info = st.session_state.get("olap_last", "")
if operation:
    info += f"  ·  {operation} : " + ", ".join(
        f"{label[olap.HIERARCHIES[h][d]]} = {', '.join(v)}" for (h, d), v in active.items())
st.caption(f"Dernière opération — {info}" if info else "")

if table.empty:
    st.warning("Aucune donnée pour cette combinaison de filtres.", icon=":material/filter_alt_off:")
    st.stop()

with st.container(border=True):
    style.card_title(f"{measure} par {label[levels[depth]].lower()}"
                     + (f" et {label[olap.HIERARCHIES[col_choice][0]].lower()}" if columns else ""),
                     f"{len(table)} ligne(s)")
    decimals = 1 if "Délai" in measure else 0
    st.dataframe(table.style.format(lambda v: style.fmt(v, decimals), na_rep="–"), width="stretch")

    if not columns and len(table) <= 60:
        chart = table.reset_index()
        chart["libellé"] = chart[table.index.names].astype(str).agg(" · ".join, axis=1)
        fig = px.bar(chart, x="libellé", y=measure, labels={"libellé": "", measure: measure})
        st.plotly_chart(style.style_fig(fig, 300), width="stretch")