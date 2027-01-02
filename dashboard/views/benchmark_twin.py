
import pandas as pd
import plotly.express as px
import streamlit as st
from components.ui import load_css, render_header

st.set_page_config(
    page_title="Benchmark & Twin | InfraTwin AI",
    page_icon="📊",
    layout="wide"
)

load_css()

render_header(
    "Benchmark & Digital Twin",
    "Measure real infrastructure performance and evaluate digital twin calibration."
)

st.divider()

st.warning(
    "DEMO MODE — These are illustrative values. "
    "Locust, Prometheus and the calibration engine are not connected yet."
)

# Benchmark configuration
st.subheader("Benchmark Configuration")

col1, col2, col3 = st.columns(3)

with col1:
    target_rps = st.number_input(
        "Target requests per second",
        min_value=1,
        max_value=10000,
        value=100,
        step=10
    )

with col2:
    duration = st.number_input(
        "Test duration (seconds)",
        min_value=10,
        max_value=3600,
        value=60,
        step=10
    )

with col3:
    users = st.number_input(
        "Concurrent users",
        min_value=1,
        max_value=1000,
        value=50
    )

if st.button("Start Benchmark", type="primary"):
    st.info(
        "Demo only: Benchmark execution will be available "
        "after connecting Locust and Prometheus."
    )

st.divider()

# Benchmark results
st.subheader("Benchmark Results")

st.caption("Illustrative benchmark dataset")

kpi1, kpi2, kpi3, kpi4 = st.columns(4)

kpi1.metric("Throughput", "120 RPS", "+15%")
kpi2.metric("Average latency", "95 ms", "-8 ms")
kpi3.metric("P95 latency", "180 ms", "+12 ms")
kpi4.metric("Error rate", "1.2%", "-0.3%")

# Performance charts
st.subheader("Performance Measurements")

benchmark_data = pd.DataFrame({
    "Time (min)": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    "Latency (ms)": [90, 95, 100, 110, 120, 135, 145, 160, 170, 180],
    "Throughput (RPS)": [70, 75, 82, 90, 95, 100, 108, 112, 116, 120]
})

left, right = st.columns(2)

with left:
    latency_chart = px.line(
        benchmark_data,
        x="Time (min)",
        y="Latency (ms)",
        markers=True,
        title="Latency over time"
    )
    latency_chart.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_color="#172B4D"
    )
    st.plotly_chart(latency_chart, use_container_width=True)

with right:
    throughput_chart = px.line(
        benchmark_data,
        x="Time (min)",
        y="Throughput (RPS)",
        markers=True,
        title="Throughput over time"
    )
    throughput_chart.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_color="#172B4D"
    )
    st.plotly_chart(throughput_chart, use_container_width=True)

st.divider()

# Digital twin calibration
st.subheader("Digital Twin Calibration")

st.write(
    "Compare actual benchmark measurements against the "
    "digital twin's predictions."
)

calibration_data = pd.DataFrame({
    "Target RPS": [20, 40, 60, 80, 100],
    "Real P95 (ms)": [120, 250, 500, 650, 900],
    "Twin P95 (ms)": [130, 270, 550, 680, 950]
})

st.dataframe(
    calibration_data,
    use_container_width=True,
    hide_index=True
)

calibration_data["Difference (%)"] = (
    abs(
        calibration_data["Real P95 (ms)"]
        - calibration_data["Twin P95 (ms)"]
    )
    / calibration_data["Real P95 (ms)"]
) * 100

average_error = calibration_data["Difference (%)"].mean()

cal1, cal2 = st.columns(2)

with cal1:
    st.metric(
        "Average calibration error",
        f"{average_error:.2f}%"
    )

with cal2:
    st.metric(
        "Calibration status",
        "Demo calibrated"
    )

comparison_chart = px.line(
    calibration_data,
    x="Target RPS",
    y=["Real P95 (ms)", "Twin P95 (ms)"],
    markers=True,
    title="Real vs Digital Twin P95 Latency"
)

comparison_chart.update_layout(
    plot_bgcolor="white",
    paper_bgcolor="white",
    font_color="#172B4D",
    legend_title_text="Measurement"
)

st.plotly_chart(comparison_chart, use_container_width=True)

st.info(
    "Next integration: Connect Locust for real load testing, "
    "Prometheus for monitoring and the calibration engine "
    "for updating digital twin parameters."
)
