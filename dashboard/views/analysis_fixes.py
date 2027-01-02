
import pandas as pd
import plotly.express as px
import streamlit as st
from components.ui import load_css, render_header

st.set_page_config(
    page_title="Analysis & Fixes | InfraTwin AI",
    page_icon="🤖",
    layout="wide"
)

load_css()

render_header(
    "AI Analysis & Recommendations",
    "Detect infrastructure anomalies, predict performance and identify bottlenecks."
)

st.divider()

st.warning(
    "DEMO MODE — Predictions and recommendations below are illustrative. "
    "The machine learning models are not connected yet."
)

# AI model status
st.subheader("AI Model Status")

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Performance Prediction", "Demo model")

with col2:
    st.metric("Anomaly Detection", "Demo model")

with col3:
    st.metric("Bottleneck Detection", "Demo analysis")

st.divider()

# Performance predictions
st.subheader("Performance Predictions")

kpi1, kpi2, kpi3 = st.columns(3)

kpi1.metric("Predicted P95 latency", "320 ms")
kpi2.metric("Predicted throughput", "185 RPS")
kpi3.metric("Predicted error rate", "3.5%")

prediction_data = pd.DataFrame({
    "Traffic (RPS)": [50, 100, 150, 200, 250, 300],
    "Predicted P95 Latency (ms)": [100, 140, 190, 320, 450, 650],
    "Predicted Throughput (RPS)": [50, 100, 145, 185, 210, 230]
})

left, right = st.columns(2)

with left:
    fig = px.line(
        prediction_data,
        x="Traffic (RPS)",
        y="Predicted P95 Latency (ms)",
        markers=True,
        title="Predicted Latency vs Traffic"
    )
    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_color="#172B4D"
    )
    st.plotly_chart(fig, use_container_width=True)

with right:
    fig = px.line(
        prediction_data,
        x="Traffic (RPS)",
        y="Predicted Throughput (RPS)",
        markers=True,
        title="Predicted Throughput vs Traffic"
    )
    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_color="#172B4D"
    )
    st.plotly_chart(fig, use_container_width=True)

st.divider()

# Anomaly detection
st.subheader("Anomaly Detection")

anomaly_data = pd.DataFrame({
    "Time": [
        "10:00", "10:05", "10:10",
        "10:15", "10:20", "10:25"
    ],
    "CPU (%)": [45, 50, 55, 92, 95, 60],
    "Memory (%)": [55, 56, 58, 60, 62, 61],
    "Latency (ms)": [100, 110, 120, 400, 450, 130],
    "Status": [
        "Normal", "Normal", "Normal",
        "Anomaly", "Anomaly", "Normal"
    ]
})

st.dataframe(
    anomaly_data,
    use_container_width=True,
    hide_index=True
)

anomaly_count = (
    anomaly_data["Status"] == "Anomaly"
).sum()

st.metric("Detected anomalies", anomaly_count)

st.divider()

# Bottleneck identification
st.subheader("Infrastructure Bottlenecks")

bottleneck_data = pd.DataFrame({
    "Component": [
        "Payment Service",
        "Order Service",
        "Inventory Service"
    ],
    "CPU Utilization (%)": [92, 75, 48],
    "Memory Utilization (%)": [70, 65, 50],
    "P95 Latency (ms)": [450, 250, 120],
    "Status": [
        "High pressure",
        "Moderate pressure",
        "Normal"
    ]
})

st.dataframe(
    bottleneck_data,
    use_container_width=True,
    hide_index=True
)

st.error(
    "Potential bottleneck: Payment Service — high CPU utilization "
    "and elevated latency in the illustrative dataset."
)

st.divider()

# Recommendations
st.subheader("AI Infrastructure Recommendations")

recommendations = [
    {
        "title": "Increase Payment Service replicas",
        "description": (
            "Consider increasing the number of replicas "
            "to distribute incoming requests."
        ),
        "priority": "High",
        "expected_impact": "Potential latency reduction"
    },
    {
        "title": "Review CPU allocation",
        "description": (
            "Review CPU requests and limits for the Payment Service."
        ),
        "priority": "Medium",
        "expected_impact": "Better resource allocation"
    },
    {
        "title": "Monitor service response time",
        "description": (
            "Investigate the latency increase and monitor "
            "the service under higher traffic."
        ),
        "priority": "Medium",
        "expected_impact": "Earlier bottleneck detection"
    }
]

for recommendation in recommendations:

    with st.container(border=True):

        col1, col2 = st.columns([3, 1])

        with col1:
            st.markdown(f"**{recommendation['title']}**")
            st.write(recommendation["description"])
            st.caption(recommendation["expected_impact"])

        with col2:
            if recommendation["priority"] == "High":
                st.error("High priority")
            else:
                st.warning("Medium priority")

st.info(
    "Next integration: Train a Random Forest Regressor for performance "
    "prediction and an Isolation Forest for anomaly detection. "
    "Recommendations will then be generated from actual analysis results."
)
