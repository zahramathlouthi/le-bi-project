"""Run the whole process page. Owner: Member 1.

One button chains: connection test -> ETL -> dashboard refresh,
with no user action in between. Stops with a clear message at the first failure.
"""
import streamlit as st

import db
import etl

if "cfg" not in st.session_state:
    st.session_state.cfg = db.load_config()
st.session_state.setdefault("source_files", [])
cfg = st.session_state.cfg

st.title("🚀 Exécuter tout le processus")
st.write("Enchaîne automatiquement : **1. test de connexion → 2. ETL → 3. actualisation du tableau de bord**.")
st.caption(f"Base utilisée : {cfg.get('database')} sur {cfg.get('host')}:{cfg.get('port')} "
           "(modifiable dans la page Configuration).")

if st.button("🚀 Exécuter tout le processus", type="primary"):
    bar = st.progress(0.0, text="Démarrage…")
    with st.status("Étape 1/3 : test de la connexion…", expanded=True) as status:
        ok, message = db.test_connection(cfg)
        st.session_state.connexion_ok = ok
        st.write(("✅ " if ok else "❌ ") + message)
        if not ok:
            status.update(label="Processus arrêté : connexion impossible", state="error")
            st.stop()
        bar.progress(0.1, text="Connexion OK")

        status.update(label="Étape 2/3 : ETL (dimensions puis faits)…")
        stats = etl.run(
            cfg,
            progress_cb=lambda f: bar.progress(0.1 + 0.8 * f, text=f"ETL : {int(f * 100)} %"),
            log_cb=lambda m: st.write("• " + m),
            source_files=st.session_state.source_files or None,
        )
        st.session_state.last_etl = stats
        if stats["status"] != "SUCCES":
            st.write("❌ " + (stats["errors"][0] if stats["errors"] else "ETL en échec"))
            status.update(label="Processus arrêté : échec de l'ETL", state="error")
            st.stop()

        status.update(label="Étape 3/3 : actualisation du tableau de bord…")
        st.cache_data.clear()  # forces the Dashboard and OLAP pages to reload the new data
        bar.progress(1.0, text="Terminé")
        st.write("✅ Tableau de bord actualisé")
        status.update(label="Processus terminé avec succès", state="complete", expanded=False)

    c1, c2, c3 = st.columns(3)
    c1.metric("Commandes chargées", stats["rows_loaded"].get("fact_commande", 0))
    c2.metric("Lignes rejetées", stats["rows_rejected"])
    c3.metric("Durée ETL", f"{stats['duration_s']} s")
    st.info("📊 Ouvrez la page **Dashboard** dans le menu de gauche : elle affiche les nouvelles données.")
