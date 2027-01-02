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
    "Infrastructure import and JSON export are available. "
    "Benchmark, simulation, analysis, and business views use illustrative demo data."
)

with st.sidebar.expander("Local services and experiment settings"):
    st.markdown(
        "- Catalog API: http://localhost:8001/docs\n"
        "- Checkout API: http://localhost:8002/docs\n"
        "- Mock payment API: http://localhost:8003/docs\n"
        "- Prometheus: http://localhost:9090\n"
        "- Grafana: http://localhost:3000"
    )
    st.code(
        "training: 1x-3x normal traffic\n"
        "validation: 4x-6x normal traffic\n"
        "breaking point: p95 > 500 ms OR error rate > 1%",
        language="text",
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
