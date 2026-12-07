"""Dashboard page: KPIs and three charts that follow the sidebar filters. Owner: Member 2."""
import plotly.express as px
import streamlit as st

import dashboard
import db
import style


@st.cache_data(show_spinner="Chargement des commandes…")
def get_orders(cfg):
    """Read the warehouse once, then reuse the result while filters change."""
    return dashboard.load_orders(cfg)


# 1. Load the data, with a clear message instead of a crash if PostgreSQL is unreachable
try:
    orders = get_orders(db.load_config())
except ConnectionError as e:
    style.page_header("Tableau de bord")
    st.error(f"Impossible de lire l'entrepôt de données. {e}", icon=":material/error:")
    st.info("Vérifiez la connexion sur la page Configuration, puis rechargez cette page.")
    st.stop()

if orders.empty:
    style.page_header("Tableau de bord")
    st.warning("L'entrepôt est vide. Lancez l'ETL depuis la page ETL.", icon=":material/info:")
    st.stop()

# 2. Filters in the sidebar
year_min, year_max = int(orders["annee"].min()), int(orders["annee"].max())
with st.sidebar:
    st.markdown("#### Filtres")
    filters = {
        "annees": st.slider("Période", year_min, year_max, (year_min, year_max)),
        "fournisseurs": st.multiselect("Fournisseurs", sorted(orders["nom_fournisseur"].unique()),
                                       placeholder="Tous"),
        "pays_livraison": st.multiselect("Pays de livraison", sorted(orders["pays_livraison"].unique()),
                                         placeholder="Tous"),
        "tranches": st.multiselect("Tranche horaire", ["Nuit", "Matin", "Après-midi", "Soir"],
                                   placeholder="Toutes"),
    }

df = dashboard.load(filters, orders)
lo, hi = filters["annees"]
style.page_header(
    "Tableau de bord",
    f"{style.fmt(len(df))} commandes de {lo} à {hi}"
    + ("" if len(df) == len(orders) else f" · {len(df) / len(orders):.0%} du total"))

if df.empty:
    st.warning("Aucune commande ne correspond à ces filtres.", icon=":material/filter_alt_off:")
    st.stop()

# 3. Headline numbers
k = dashboard.kpis(df)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Commandes", style.fmt(k["commandes"]), border=True)
c2.metric("Valeur totale", style.fmt(k["valeur_totale"]), border=True)
c3.metric("Valeur moyenne", style.fmt(k["panier_moyen"]), border=True,
          help="Valeur moyenne d'une commande")
c4.metric("Délai moyen", f"{style.fmt(k['delai_moyen'], 1)} min", border=True,
          help="Temps de livraison moyen, en minutes")

# 4. Chart 1 – line: value over time
with st.container(border=True):
    style.card_title("Évolution de la valeur des commandes",
                     "Valeur totale commandée chaque année")
    per_year = dashboard.value_per_year(df)
    fig = px.area(per_year, x="annee", y="valeur", markers=True,
                  labels={"annee": "Année", "valeur": "Valeur"})
    fig.update_traces(line=dict(width=2.5), fillcolor="rgba(14,124,123,0.10)")
    # Whole years only on the axis (no "2,000.5"); one tick per year when few years are shown
    fig.update_xaxes(tickformat="d", dtick=1 if hi - lo <= 12 else None,
                     range=[per_year["annee"].min() - 0.4, per_year["annee"].max() + 0.4])
    st.plotly_chart(style.style_fig(fig, 320), width="stretch")

left, right = st.columns(2)

# 5. Chart 2 – histogram: how order values are distributed
with left.container(border=True):
    style.card_title("Distribution des montants", "Nombre de commandes par tranche de valeur")
    fig = px.histogram(df, x="prix_commande", nbins=25,
                       labels={"prix_commande": "Valeur d'une commande"})
    fig.update_traces(marker_line_width=0)
    fig.update_layout(bargap=0.08, yaxis_title="Commandes")
    st.plotly_chart(style.style_fig(fig), width="stretch")

# 6. Chart 3 – bar: top 10 suppliers
with right.container(border=True):
    style.card_title("Top 10 fournisseurs", "Classés par valeur totale commandée")
    top = dashboard.top_suppliers(df, 10).sort_values("prix_commande")
    fig = px.bar(top, x="prix_commande", y="nom_fournisseur", orientation="h",
                 text=top["prix_commande"].map(style.fmt),
                 labels={"prix_commande": "Valeur totale", "nom_fournisseur": ""})
    fig.update_traces(textposition="inside", insidetextanchor="end",
                      textfont=dict(color="white", size=12))
    st.plotly_chart(style.style_fig(fig), width="stretch")

with st.expander("Voir les commandes filtrées"):
    st.dataframe(df, width="stretch", hide_index=True)
