"""InfraTwin infrastructure importer."""

import os

import streamlit as st
from views.infrastructure import render

st.set_page_config(page_title="InfraTwin AI", layout="wide")
st.title(os.getenv("DASHBOARD_TITLE", "InfraTwin AI"))
st.subheader("Import infrastructure")
render()

with st.expander("Local services and experiment settings"):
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
