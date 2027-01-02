
import pandas as pd
import plotly.express as px
import streamlit as st
from components.ui import load_css, render_header

st.set_page_config(
    page_title="Simulation | InfraTwin AI",
    page_icon="🧪",
    layout="wide"
)

load_css()

render_header(
    "Infrastructure Simulation",
    "Configure realistic workload profiles and evaluate infrastructure performance."
)

st.divider()

st.warning(
    "DEMO MODE — Workload configuration is functional, "
    "but simulation results are illustrative until the SimPy engine is connected."
)

# --------------------------------------------------
# WORKLOAD PROFILE
# --------------------------------------------------

st.subheader("Workload Profile")

st.write(
    "Define the expected traffic characteristics "
    "that the digital twin should simulate."
)

# Traffic intensity
st.markdown("#### 1. Traffic Intensity")

col1, col2, col3 = st.columns(3)

with col1:
    expected_rps = st.number_input(
        "Expected RPS",
        min_value=1,
        max_value=100000,
        value=100,
        step=10,
        help="Normal expected requests per second."
    )

with col2:
    peak_rps = st.number_input(
        "Peak RPS",
        min_value=1,
        max_value=100000,
        value=500,
        step=10,
        help="Maximum expected requests per second."
    )

with col3:
    concurrent_users = st.number_input(
        "Concurrent Users",
        min_value=1,
        max_value=100000,
        value=200,
        step=10,
        help="Number of simultaneous users."
    )

if peak_rps < expected_rps:
    st.error("Peak RPS must be greater than or equal to Expected RPS.")

st.divider()

# Request configuration
st.markdown("#### 2. Request Configuration")

col1, col2 = st.columns(2)

with col1:
    request_types = st.multiselect(
        "Request Types",
        options=["GET", "POST", "PUT", "PATCH", "DELETE"],
        default=["GET", "POST"],
        help="HTTP methods used by the workload."
    )

with col2:
    read_ratio = st.slider(
        "Read Requests (%)",
        min_value=0,
        max_value=100,
        value=80,
        help="Percentage of requests that are read operations."
    )

    write_ratio = 100 - read_ratio

    st.metric(
        "Write Requests",
        f"{write_ratio}%"
    )

st.caption(
    f"Read / Write Ratio: {read_ratio}% / {write_ratio}%"
)

st.divider()

# Traffic pattern
st.markdown("#### 3. Traffic Pattern")

traffic_pattern = st.selectbox(
    "Select Traffic Pattern",
    options=[
        "Constant",
        "Gradual Increase",
        "Sudden Spike",
        "Periodic"
    ],
    help="Defines how the incoming traffic changes during simulation."
)

pattern_descriptions = {
    "Constant": "Traffic remains approximately stable throughout the simulation.",
    "Gradual Increase": "Traffic progressively increases from normal to peak RPS.",
    "Sudden Spike": "Traffic suddenly jumps from normal to peak RPS.",
    "Periodic": "Traffic increases and decreases in repeated cycles."
}

st.info(pattern_descriptions[traffic_pattern])

st.divider()

# Additional simulation settings
st.subheader("Simulation Settings")

col1, col2 = st.columns(2)

with col1:
    simulation_duration = st.number_input(
        "Simulation Duration (seconds)",
        min_value=10,
        max_value=3600,
        value=120,
        step=10
    )

with col2:
    failure_scenario = st.selectbox(
        "Failure Scenario",
        options=[
            "No Failure",
            "Service Unavailable",
            "Network Latency Spike",
            "High CPU Utilization"
        ]
    )

# --------------------------------------------------
# WORKLOAD PROFILE SUMMARY
# --------------------------------------------------

st.divider()

st.subheader("Workload Profile Summary")

profile_data = {
    "expected_rps": expected_rps,
    "peak_rps": peak_rps,
    "concurrent_users": concurrent_users,
    "request_types": request_types,
    "read_write_ratio": {
        "read": read_ratio,
        "write": write_ratio
    },
    "traffic_pattern": traffic_pattern,
    "simulation_duration": simulation_duration,
    "failure_scenario": failure_scenario
}

summary_col1, summary_col2 = st.columns(2)

with summary_col1:
    st.markdown("**Traffic Configuration**")
    st.write(f"Expected RPS: {expected_rps}")
    st.write(f"Peak RPS: {peak_rps}")
    st.write(f"Concurrent Users: {concurrent_users}")

with summary_col2:
    st.markdown("**Request Configuration**")
    st.write(
        "Request Types: "
        + (", ".join(request_types) if request_types else "None selected")
    )
    st.write(f"Read Ratio: {read_ratio}%")
    st.write(f"Write Ratio: {write_ratio}%")
    st.write(f"Traffic Pattern: {traffic_pattern}")

# --------------------------------------------------
# RUN SIMULATION
# --------------------------------------------------

st.divider()

if st.button("Run Simulation", type="primary"):

    if peak_rps < expected_rps:
        st.error("Please correct the RPS values before continuing.")

    elif not request_types:
        st.error("Please select at least one request type.")

    else:
        st.session_state["workload_profile"] = profile_data

        st.success("Workload profile saved successfully!")

        st.info(
            "The configuration is ready for the SimPy integration. "
            "Actual simulation execution is not connected yet."
        )

# --------------------------------------------------
# DISPLAY SAVED CONFIGURATION
# --------------------------------------------------

if "workload_profile" in st.session_state:

    st.divider()
    st.subheader("Saved Workload Configuration")

    saved_profile = st.session_state["workload_profile"]

    st.json(saved_profile)

# --------------------------------------------------
# DEMO SIMULATION RESULTS
# --------------------------------------------------

st.divider()

st.subheader("Simulation Results")

st.caption(
    "Illustrative results only — not calculated from the selected workload."
)

kpi1, kpi2, kpi3, kpi4 = st.columns(4)

kpi1.metric("Predicted P95 Latency", "320 ms")
kpi2.metric("Predicted Throughput", "185 RPS")
kpi3.metric("Predicted Error Rate", "3.5%")
kpi4.metric("Average Queue Length", "24")

simulation_data = pd.DataFrame({
    "Time (seconds)": [0, 20, 40, 60, 80, 100, 120],
    "Latency (ms)": [100, 120, 160, 220, 280, 320, 310],
    "Throughput (RPS)": [100, 120, 150, 170, 180, 185, 185],
    "Queue Length": [2, 4, 8, 12, 18, 24, 22]
})

tab1, tab2, tab3 = st.tabs([
    "Latency",
    "Throughput",
    "Queue Length"
])

with tab1:
    fig = px.line(
        simulation_data,
        x="Time (seconds)",
        y="Latency (ms)",
        markers=True,
        title="Predicted Latency"
    )
    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_color="#172B4D"
    )
    st.plotly_chart(fig, use_container_width=True)

with tab2:
    fig = px.line(
        simulation_data,
        x="Time (seconds)",
        y="Throughput (RPS)",
        markers=True,
        title="Predicted Throughput"
    )
    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_color="#172B4D"
    )
    st.plotly_chart(fig, use_container_width=True)

with tab3:
    fig = px.line(
        simulation_data,
        x="Time (seconds)",
        y="Queue Length",
        markers=True,
        title="Predicted Queue Length"
    )
    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_color="#172B4D"
    )
    st.plotly_chart(fig, use_container_width=True)

st.info(
    "Next: Connect the saved workload profile to the SimPy "
    "simulation engine to generate actual performance predictions."
)
