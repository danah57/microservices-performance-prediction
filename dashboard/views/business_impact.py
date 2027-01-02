
import pandas as pd
import plotly.express as px
import streamlit as st
from components.ui import load_css, render_header

st.set_page_config(
    page_title="Business Impact | InfraTwin AI",
    page_icon="💼",
    layout="wide"
)

load_css()

render_header(
    "Business Impact",
    "Understand how infrastructure performance affects business operations and revenue."
)

st.divider()

st.warning(
    "DEMO MODE — Business figures are illustrative. "
    "They are not calculated from real infrastructure or transaction data."
)

# Business inputs
st.subheader("Business Parameters")

col1, col2, col3 = st.columns(3)

with col1:
    average_order_value = st.number_input(
        "Average order value (currency units)",
        min_value=1.0,
        value=50.0,
        step=5.0
    )

with col2:
    total_orders = st.number_input(
        "Orders per hour",
        min_value=1,
        value=1000,
        step=100
    )

with col3:
    at_risk_percentage = st.slider(
        "Estimated percentage of orders at risk",
        min_value=0,
        max_value=100,
        value=10
    )

st.divider()

# Before and after assumptions
st.subheader("Compare Business Scenarios")

before_risk = at_risk_percentage

after_risk = st.slider(
    "Expected percentage of orders at risk after improvement",
    min_value=0,
    max_value=100,
    value=max(0, before_risk - 5)
)

before_orders_at_risk = (
    total_orders * before_risk / 100
)

after_orders_at_risk = (
    total_orders * after_risk / 100
)

before_revenue_at_risk = (
    before_orders_at_risk * average_order_value
)

after_revenue_at_risk = (
    after_orders_at_risk * average_order_value
)

revenue_saved = (
    before_revenue_at_risk - after_revenue_at_risk
)

orders_saved = (
    before_orders_at_risk - after_orders_at_risk
)

st.caption(
    "These estimates assume the entered risk percentages represent "
    "orders potentially affected during one hour."
)

# Business KPI cards
st.subheader("Business Impact Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Orders at risk / hour",
    f"{before_orders_at_risk:,.0f}"
)

col2.metric(
    "Revenue at risk / hour",
    f"{before_revenue_at_risk:,.2f}"
)

col3.metric(
    "Orders saved / hour",
    f"{orders_saved:,.0f}"
)

col4.metric(
    "Revenue protected / hour",
    f"{revenue_saved:,.2f}"
)

st.divider()

# Before and after comparison
st.subheader("Before vs After Improvement")

comparison_data = pd.DataFrame({
    "Scenario": ["Before Improvement", "After Improvement"],
    "Orders at Risk": [
        before_orders_at_risk,
        after_orders_at_risk
    ],
    "Revenue at Risk": [
        before_revenue_at_risk,
        after_revenue_at_risk
    ]
})

left, right = st.columns(2)

with left:

    fig = px.bar(
        comparison_data,
        x="Scenario",
        y="Orders at Risk",
        text_auto=".0f",
        title="Orders at Risk per Hour"
    )

    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_color="#172B4D"
    )

    st.plotly_chart(fig, use_container_width=True)

with right:

    fig = px.bar(
        comparison_data,
        x="Scenario",
        y="Revenue at Risk",
        text_auto=".2f",
        title="Revenue at Risk per Hour"
    )

    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_color="#172B4D"
    )

    st.plotly_chart(fig, use_container_width=True)

st.divider()

# Business impact summary
st.subheader("Business Impact Summary")

improvement_percentage = (
    (before_revenue_at_risk - after_revenue_at_risk)
    / before_revenue_at_risk * 100
    if before_revenue_at_risk > 0
    else 0
)

summary_data = pd.DataFrame({
    "Metric": [
        "Orders at risk per hour",
        "Revenue at risk per hour"
    ],
    "Before Improvement": [
        f"{before_orders_at_risk:,.0f}",
        f"{before_revenue_at_risk:,.2f}"
    ],
    "After Improvement": [
        f"{after_orders_at_risk:,.0f}",
        f"{after_revenue_at_risk:,.2f}"
    ]
})

st.dataframe(
    summary_data,
    use_container_width=True,
    hide_index=True
)

st.success(
    f"Estimated revenue-at-risk reduction: "
    f"{improvement_percentage:.1f}%"
)

st.info(
    "Next integration: Connect simulation and AI analysis outputs "
    "to estimate the business impact of infrastructure improvements "
    "using real business inputs."
)
