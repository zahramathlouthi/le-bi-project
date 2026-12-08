"""Forecast page: choose a measure and a model, train it, compare actual vs predicted.
Owner: Member 2 (Part D, bonus)."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import dashboard
import db
import ml
import style

style.page_header("Prévision", "Anticiper la mesure du prochain trimestre à partir des trimestres passés.")


@st.cache_data(show_spinner="Chargement des commandes…")
def get_orders(cfg):
    return dashboard.load_orders(cfg)


try:
    orders = get_orders(db.load_config())
except ConnectionError as e:
    st.error(f"Impossible de lire l'entrepôt de données. {e}", icon=":material/error:")
    st.stop()

# 1. Settings
with st.container(border=True):
    style.card_title("Paramètres du modèle",
                     "Le modèle apprend sur les trimestres avant l'année de test, puis il est évalué sur la suite.")
    c1, c2, c3 = st.columns(3)
    measure = c1.selectbox("Mesure à prévoir", list(ml.MEASURES))
    model_name = c2.selectbox("Modèle", list(ml.MODELS))
    test_from = c3.slider("Tester à partir de", 1995, 2006, 2004)
    if st.button("Entraîner le modèle", type="primary", icon=":material/model_training:"):
        try:
            st.session_state.ml_result = ml.train(orders, measure, model_name, test_from)
            st.session_state.ml_settings = (measure, model_name, test_from)
        except ValueError as e:
            st.error(str(e), icon=":material/error:")

result = st.session_state.get("ml_result")
if result is None:
    st.info("Choisissez une mesure et un modèle, puis cliquez sur « Entraîner le modèle ».",
            icon=":material/info:")
    st.stop()

measure, model_name, test_from = st.session_state.ml_settings
k, s, nxt = result["metrics"], result["series"], result["forecast"]

# 2. Scores
c1, c2, c3, c4 = st.columns(4)
c1.metric("Erreur moyenne (MAPE)", f"{k['MAPE']:.0%}",
          delta=f"{(k['MAPE'] - k['MAPE_naif']) * 100:+.0f} pts vs méthode naïve", delta_color="inverse",
          border=True, help="Écart moyen entre la prévision et la réalité, en %. Plus bas = mieux.")
c2.metric("R²", f"{k['R2']:.2f}", border=True,
          help="Part des variations expliquée par le modèle (1 = parfait, 0 = pas mieux que la moyenne).")
c3.metric("Erreur absolue (MAE)", style.fmt(k["MAE"]), border=True)
c4.metric(f"Prévision {nxt['periode']}", style.fmt(nxt["valeur"]), border=True)

# 3. Actual vs predicted
with st.container(border=True):
    style.card_title(f"{measure} : valeurs réelles et prévues",
                     f"Entraînement sur {k['n_train']} trimestres · test sur {k['n_test']} trimestres "
                     f"(zone grisée, à partir de {test_from})")
    test_start = s.loc[s["annee"] >= test_from, "periode"].iloc[0]
    fig = go.Figure()
    fig.add_vrect(x0=test_start, x1=s["periode"].iloc[-1], fillcolor="#5B6B76", opacity=0.07, line_width=0)
    fig.add_trace(go.Scatter(x=s["periode"], y=s["valeur"], name="Réel",
                             line=dict(color=style.ACCENT, width=2)))
    fig.add_trace(go.Scatter(x=s["periode"], y=s["prevision"], name="Prévu",
                             line=dict(color="#E07A2F", width=2.5, dash="dash")))
    fig.add_trace(go.Scatter(x=[nxt["periode"]], y=[nxt["valeur"]], name=f"Prévision {nxt['periode']}",
                             mode="markers", marker=dict(color="#E07A2F", size=12, symbol="star")))
    style.style_fig(fig, 380)
    fig.update_layout(showlegend=True, legend=dict(orientation="h", y=1.08, x=0),
                      xaxis=dict(nticks=12), yaxis_title=measure)
    st.plotly_chart(fig, width="stretch")

# 4. Explanation for the decision-maker
with st.container(border=True):
    style.card_title("Comment lire cette prévision")
    better = k["MAPE"] < k["MAPE_naif"]
    st.markdown(
        f"- Le modèle **{model_name.lower()}** prévoit chaque trimestre à partir des **3 trimestres précédents**, "
        f"de leur moyenne, de la tendance et du numéro de trimestre.\n"
        f"- Sur la période de test, il se trompe en moyenne de **{k['MAPE']:.0%}**, contre "
        f"**{k['MAPE_naif']:.0%}** pour la méthode naïve « comme le trimestre précédent ».\n"
        + ("- Le modèle fait **mieux** que la méthode naïve : il apporte une information utile.\n" if better else
           "- Le modèle ne fait **pas mieux** que la méthode naïve : la prévision est à prendre avec prudence.\n")
        + f"- Pour **{nxt['periode']}**, il anticipe une {measure.lower()} d'environ **{style.fmt(nxt['valeur'])}**.")
    if model_name == "Régression linéaire":
        coefs = pd.DataFrame({"Variable": ml.FEATURES, "Coefficient": result["model"].coef_})
        with st.expander("Voir les coefficients du modèle"):
            st.dataframe(coefs, hide_index=True, width="stretch")
            st.caption("Un coefficient positif sur lag1 signifie : plus le trimestre précédent est élevé, "
                       "plus la prévision est élevée.")