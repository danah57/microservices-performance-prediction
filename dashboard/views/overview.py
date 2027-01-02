import pandas as pd
import plotly.express as px
import streamlit as st
from components.ui import render_header, render_kpis, render_section

render_header(
    "System Overview",
    "A high-level view of infrastructure and application performance.",
)

st.caption(
    "Illustrative demo data only — these values are not collected from a real application."
)

render_kpis([
    {"label": "Throughput", "value": "120 RPS", "delta": "Demo"},
    {"label": "p95 Latency", "value": "180 ms", "delta": "Demo"},
    {"label": "Error Rate", "value": "1.2%", "delta": "Demo"},
    {"label": "CPU Utilization", "value": "68%", "delta": "Demo"},
])

st.divider()
render_section("Performance Overview")

demo_data = pd.DataFrame({
    "Time": ["10:00", "10:05", "10:10", "10:15", "10:20", "10:25"],
    "Latency (ms)": [120, 135, 150, 145, 180, 165],
    "Throughput (RPS)": [80, 95, 105, 110, 120, 115],
})

chart = px.line(
    demo_data,
    x="Time",
    y=["Latency (ms)", "Throughput (RPS)"],
    markers=True,
    title="Illustrative latency and throughput",
)
st.plotly_chart(chart, use_container_width=True)

render_section("Service Status")
col1, col2, col3 = st.columns(3)

with col1:
    st.success("Payment service\n\nDemo status: Healthy")
with col2:
    st.success("Order service\n\nDemo status: Healthy")
with col3:
    st.warning("Inventory service\n\nDemo status: Attention")
