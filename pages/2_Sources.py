"""Data sources page. Owner: Member 1.

Pick the source files (P1–P11 folders, here P3) and preview them:
first 10 rows, number of rows, number of columns.
The selection is kept in st.session_state["source_files"] for the ETL.
"""
from pathlib import Path

import streamlit as st

import db
import etl

if "cfg" not in st.session_state:
    st.session_state.cfg = db.load_config()
st.session_state.setdefault("source_files", [])

st.title("📁 Sources de données")
st.caption("Placez les fichiers des dossiers P1 à P11 dans le dossier data/ du projet "
           "(ici : Projet3.csv, et éventuellement pays.csv comme 2e source).")

folder = st.text_input("Dossier des sources", str(etl.DATA_DIR))
folder_path = Path(folder)

if not folder_path.is_dir():
    st.error(f"Le dossier « {folder} » est introuvable. Vérifiez le chemin.")
    st.stop()

files = etl.list_source_files(folder_path)
if not files:
    st.warning("Aucun fichier CSV ou Excel dans ce dossier.")
    st.stop()

names = [str(f.relative_to(folder_path)) for f in files]
previous = [n for n in names if str(folder_path / n) in st.session_state.source_files]
default = previous or [n for n in names if n.lower().startswith("projet")] or names[:1]
chosen = st.multiselect("Fichiers à intégrer", names, default=default)
st.session_state.source_files = [str(folder_path / n) for n in chosen]

if not chosen:
    st.info("Sélectionnez au moins un fichier.")

for name in chosen:
    st.subheader(f"Aperçu : {name}")
    try:
        head, n_rows, n_cols = etl.preview_file(folder_path / name)
    except Exception as e:  # missing file, bad encoding, unreadable Excel...
        st.error(f"Lecture impossible de {name} : {e}")
        continue
    c1, c2 = st.columns(2)
    c1.metric("Nombre de lignes", f"{n_rows:,}".replace(",", " "))
    c2.metric("Nombre de colonnes", n_cols)
    st.dataframe(head, width="stretch")
