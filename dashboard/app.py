"""Initial dashboard shell. Scenario controls and comparison charts are Day 4 work."""

import os

import streamlit as st

st.set_page_config(page_title="Calibrated Digital Twin", layout="wide")
st.title(os.getenv("DASHBOARD_TITLE", "Calibrated Digital Twin"))
st.caption("Five-day MVP · synthetic demo shop · local environment")

st.info(
    "This is the dashboard shell. The validated experiment, simulator outputs, and scenario "
    "comparison views will be connected as the shared contracts are implemented."
)
st.subheader("Local services")
st.markdown(
    "- Catalog API: `http://localhost:8001/docs`\n"
    "- Checkout API: `http://localhost:8002/docs`\n"
    "- Mock payment API: `http://localhost:8003/docs`\n"
    "- Prometheus: `http://localhost:9090`\n"
    "- Grafana: `http://localhost:3000`"
)
st.subheader("Experiment contract")
st.code(
    "training: 1x–3x normal traffic\n"
    "validation: 4x–6x normal traffic\n"
    "breaking point: p95 > 500 ms OR error rate > 1%",
    language="text",
)
