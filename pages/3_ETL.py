"""ETL page. Owner: Member 1.

"Lancer l'ETL" button -> etl.run() loads the dimensions, then the fact table (pygrametl).
Shows a progress bar and the execution log (rows loaded, errors, duration),
then the run history (etl_historique) and exports (CSV / Excel).
"""
import io

import streamlit as st

import db
import etl

if "cfg" not in st.session_state:
    st.session_state.cfg = db.load_config()
st.session_state.setdefault("source_files", [])
st.session_state.setdefault("last_etl", None)
cfg = st.session_state.cfg


def show_stats(stats):
    """Display the result of one ETL run (shared with the Run all page)."""
    if stats["status"] == "SUCCES":
        st.success("ETL terminé avec succès.")
    else:
        st.error(stats["errors"][0] if stats["errors"] else "ETL en échec.")
    loaded = stats["rows_loaded"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Lignes lues", stats["rows_read"])
    c2.metric("Faits chargés", loaded.get("fact_commande", 0))
    c3.metric("Lignes rejetées", stats["rows_rejected"])
    c4.metric("Durée", f"{stats['duration_s']} s")
    if loaded:
        st.write("Lignes chargées par table :", loaded)
    rejects = [e for e in stats["errors"] if not e.startswith("ETL interrompu")]
    if rejects:
        with st.expander(f"Lignes rejetées ({len(rejects)})"):
            for e in rejects:
                st.write("• " + e)
    with st.expander("Journal d'exécution"):
        st.code("\n".join(stats.get("log", [])))


st.title("🔄 ETL : chargement de l'entrepôt")
st.write("Charge **d'abord les dimensions** (date, heure, fournisseur, adresse, pays) "
         "**puis la table des faits** `fact_commande`, avec pygrametl.")
files = st.session_state.source_files
st.write("Fichiers sources :", ", ".join(f.split("/")[-1].split("\\")[-1] for f in files)
         if files else "data/Projet3.csv (par défaut)")

if st.button("▶️ Lancer l'ETL", type="primary"):
    bar = st.progress(0.0, text="Démarrage…")
    live_log = st.empty()
    lines = []

    def on_progress(fraction):
        bar.progress(fraction, text=f"{int(fraction * 100)} %")

    def on_log(message):
        lines.append(message)
        live_log.code("\n".join(lines[-8:]))

    stats = etl.run(cfg, progress_cb=on_progress, log_cb=on_log, source_files=files or None)
    live_log.empty()
    st.session_state.last_etl = stats
    st.cache_data.clear()            # the dashboard must reload the new data
    show_stats(stats)
elif st.session_state.last_etl:
    st.caption("Dernière exécution :")
    show_stats(st.session_state.last_etl)

# ---------------------------------------------------------------------
# History + exports (bonus)
# ---------------------------------------------------------------------
st.divider()
st.subheader("🕓 Historique des exécutions")
try:
    history = etl.get_history(cfg)
except ConnectionError as e:
    st.error(f"Historique indisponible : {e}")
    history = None

if history is not None:
    if history.empty:
        st.info("Aucune exécution enregistrée pour l'instant.")
    else:
        st.dataframe(history, width="stretch", hide_index=True)
        st.download_button("⬇️ Historique (CSV)", history.to_csv(index=False).encode("utf-8-sig"),
                           "historique_etl.csv", "text/csv")

st.subheader("⬇️ Exporter les données de l'entrepôt")
EXPORT_QUERY = """
SELECT f.id_commande, d.date_complete, d.annee, d.trimestre, d.mois, h.heure_key AS heure,
       h.tranche, fo.nom_fournisseur, a.adresse,
       po.libelle_pays AS pays_origine, pl.libelle_pays AS pays_livraison,
       f.qte, f.prix_commande, f.temps_livraison_min, f.prix_unitaire
FROM fact_commande f
JOIN dim_date d         ON d.date_key = f.date_key
JOIN dim_heure h        ON h.heure_key = f.heure_key
JOIN dim_fournisseur fo ON fo.fournisseur_key = f.fournisseur_key
JOIN dim_adresse a      ON a.adresse_key = f.adresse_key
JOIN dim_pays po        ON po.pays_key = f.pays_origine_key
JOIN dim_pays pl        ON pl.pays_key = f.pays_livraison_key
ORDER BY f.id_commande
"""
if st.button("Préparer l'export"):
    try:
        data = db.read_sql(cfg, EXPORT_QUERY)
        if data.empty:
            st.warning("L'entrepôt est vide : lancez d'abord l'ETL.")
        else:
            excel = io.BytesIO()
            data.to_excel(excel, index=False, sheet_name="commandes")
            c1, c2 = st.columns(2)
            c1.download_button("📄 CSV", data.to_csv(index=False).encode("utf-8-sig"),
                               "commandes_dw.csv", "text/csv")
            c2.download_button("📊 Excel", excel.getvalue(), "commandes_dw.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            st.caption(f"{len(data)} lignes prêtes à télécharger.")
    except ConnectionError as e:
        st.error(f"Export impossible : {e}")
