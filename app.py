"""Home page. Keep this file thin: logic lives in the modules, UI in pages/."""
import streamlit as st

st.set_page_config(page_title="LE&BI – BI Process", layout="wide")
st.title("LE&BI – BI process control panel")
st.write(
    "Use the pages in the sidebar, in order: Configuration → Sources → ETL → "
    "Dashboard → OLAP → Forecast, or 'Run all' to chain the whole process."
)
