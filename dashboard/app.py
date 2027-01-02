import os
from pathlib import Path

import streamlit as st
from components.ui import load_css

DASHBOARD_DIR = Path(__file__).resolve().parent

st.set_page_config(
    page_title=os.getenv("DASHBOARD_TITLE", "InfraTwin AI"),
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_css()

st.sidebar.title("🏗️ InfraTwin AI")
st.sidebar.caption("Calibrated Infrastructure Digital Twin")
st.sidebar.divider()
st.sidebar.info(
    "Infrastructure uploads are parsed locally. Benchmark, simulation, "
    "analysis, and business figures are illustrative demo data."
)

pages = [
    st.Page(DASHBOARD_DIR / "views" / "overview.py", title="Overview", icon="🏠", default=True),
    st.Page(DASHBOARD_DIR / "views" / "infrastructure.py", title="Infrastructure", icon="🏗️"),
    st.Page(DASHBOARD_DIR / "views" / "benchmark_twin.py", title="Benchmark & Twin", icon="📊"),
    st.Page(DASHBOARD_DIR / "views" / "simulation.py", title="Simulation", icon="🧪"),
    st.Page(DASHBOARD_DIR / "views" / "analysis_fixes.py", title="Analysis & Fixes", icon="🤖"),
    st.Page(DASHBOARD_DIR / "views" / "business_impact.py", title="Business Impact", icon="💼"),
]

navigation = st.navigation(
    {
        "MAIN": [pages[0]],
        "PLATFORM": pages[1:5],
        "BUSINESS": [pages[5]],
    }
)
navigation.run()
