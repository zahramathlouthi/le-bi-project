"""Configuration page. Owner: Member 1.

PostgreSQL connection form + "Tester la connexion" button.
The settings are kept in st.session_state["cfg"] (shared by every page)
and saved to config.json so they survive a restart.
"""
import streamlit as st

import db

# Shared settings: loaded once from config.json (or config.example.json)
if "cfg" not in st.session_state:
    st.session_state.cfg = db.load_config()
st.session_state.setdefault("connexion_ok", False)
cfg = st.session_state.cfg

st.title("⚙️ Configuration de la connexion PostgreSQL")

with st.form("form_connexion"):
    c1, c2 = st.columns(2)
    host = c1.text_input("Hôte", cfg.get("host", "localhost"))
    port = c2.number_input("Port", min_value=1, max_value=65535, value=int(cfg.get("port", 5432)))
    database = c1.text_input("Base de données", cfg.get("database", "dw_commandes"))
    user = c2.text_input("Utilisateur", cfg.get("user", "postgres"))
    password = st.text_input("Mot de passe", cfg.get("password", ""), type="password")
    tester = st.form_submit_button("🔌 Tester la connexion", type="primary")

if tester:
    st.session_state.cfg = {"host": host.strip(), "port": int(port), "database": database.strip(),
                            "user": user.strip(), "password": password}
    with st.spinner("Test de la connexion…"):
        ok, message = db.test_connection(st.session_state.cfg)
    st.session_state.connexion_ok = ok
    if ok:
        st.success(message)
        try:
            db.save_config(st.session_state.cfg)
            st.caption("Paramètres enregistrés dans config.json.")
        except OSError as e:
            st.warning(f"Connexion OK, mais impossible d'enregistrer config.json : {e}")
    else:
        st.error(message)

st.divider()
st.write("État :", "🟢 connecté" if st.session_state.connexion_ok else "🔴 non connecté")
