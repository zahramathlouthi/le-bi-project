"""Entry point: defines the navigation menu and the home page. Logic lives in the
modules, each page lives in pages/. Run with:  streamlit run app.py"""
# pygrametl must be imported before atoti and scikit-learn. On import it tries to set
# multiprocessing's start method; once another library has set it, that raises
# RuntimeError and the ETL pages crash if they are opened after OLAP or Prévision.
import pygrametl.tables  # noqa: F401  (imported early on purpose)
import streamlit as st

import style

st.set_page_config(page_title=style.APP_NAME, page_icon=":material/insights:", layout="wide")


def home():
    style.page_header(
        "Pilotage du processus BI",
        "De la donnée brute au tableau de bord, sans écrire de code.",
        eyebrow=style.APP_NAME)
    steps = [
        ("1 · Configurer", "Connexion à l'entrepôt PostgreSQL.", "pages/1_Configuration.py"),
        ("2 · Charger", "Aperçu des sources puis lancement de l'ETL.", "pages/3_ETL.py"),
        ("3 · Analyser", "Tableau de bord, cube OLAP et prévisions.", "pages/4_Dashboard.py"),
        ("4 · Automatiser", "Tout le processus en un clic.", "pages/7_Run_all.py"),
    ]
    cols = st.columns(4)
    for col, (title, text, target) in zip(cols, steps):
        with col.container(border=True):
            st.markdown(f"**{title}**")
            st.caption(text)
            st.page_link(target, label="Ouvrir", icon=":material/arrow_forward:")


pages = {
    "": [st.Page(home, title="Accueil", icon=":material/home:", default=True)],
    "Préparation": [
        st.Page("pages/1_Configuration.py", title="Configuration", icon=":material/settings:"),
        st.Page("pages/2_Sources.py", title="Sources de données", icon=":material/folder_open:"),
        st.Page("pages/3_ETL.py", title="ETL", icon=":material/sync:"),
        st.Page("pages/7_Run_all.py", title="Exécuter tout", icon=":material/play_circle:"),
    ],
    "Analyse": [
        st.Page("pages/4_Dashboard.py", title="Tableau de bord", icon=":material/dashboard:"),
        st.Page("pages/5_OLAP.py", title="Analyse OLAP", icon=":material/view_in_ar:"),
        st.Page("pages/6_Forecast.py", title="Prévision", icon=":material/trending_up:"),
    ],
}

st.logo("assets/logo.svg", size="large")   # brand at the top of the sidebar

st.navigation(pages).run()
