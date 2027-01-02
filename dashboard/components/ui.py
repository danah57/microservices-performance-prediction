from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_css():
    css_path = PROJECT_ROOT / "assets" / "style.css"
    if css_path.exists():
        css = css_path.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def render_header(title, description):
    st.title(title)
    st.markdown(
        f'<p class="muted-text">{description}</p>',
        unsafe_allow_html=True,
    )


def render_kpis(metrics):
    columns = st.columns(len(metrics))
    for column, metric in zip(columns, metrics, strict=True):
        with column:
            st.metric(
                label=metric["label"],
                value=metric["value"],
                delta=metric.get("delta"),
            )


def render_section(title):
    st.markdown(f"### {title}")
