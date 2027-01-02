"""Read-only infrastructure review. Uploaded definitions are never deployed."""

from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st
import yaml
from components.ui import load_css, render_header

from digital_twin.ingestion.parser_service import parse_infrastructure
from digital_twin.ingestion.system_yaml import load_system_config


def render() -> None:
    load_css()
    render_header(
        "Infrastructure Import",
        "Inspect infrastructure definitions and export a validated normalized model.",
    )
    mode = st.radio("Input", ["Infrastructure files", "Existing system YAML"], horizontal=True)
    if mode == "Existing system YAML":
        upload = st.file_uploader("Validate a legacy twin configuration", type=["yaml", "yml"])
        if upload:
            with TemporaryDirectory() as folder:
                path = Path(folder) / "system.yaml"
                path.write_bytes(upload.getvalue())
                try:
                    config = load_system_config(path)
                except (ValueError, yaml.YAMLError, RecursionError):
                    st.error("Invalid system configuration.")
                    return
            st.code(yaml.safe_dump(config.model_dump(), sort_keys=False), "yaml")
        return

    st.caption(
        "Select Kubernetes manifests or Compose files together. "
        "Dockerfiles, .env names and profiles are optional. "
        "Use the CLI for nested project directories."
    )
    name = st.text_input("Infrastructure name", "infrastructure")
    uploads = st.file_uploader("Select files", accept_multiple_files=True)
    if not uploads:
        return
    with TemporaryDirectory() as folder:
        for upload in uploads:
            filename = upload.name
            if (
                not filename
                or filename in {".", ".."}
                or filename != Path(filename).name
                or any(ch in filename for ch in ("/", chr(92), ":", chr(0)))
                or len(filename.encode()) > 240
            ):
                st.error("Use simple, distinct file names.")
                return
            path = Path(folder) / filename
            if path.exists():
                st.error("Duplicate file names. Use the CLI to preserve folder paths.")
                return
            path.write_bytes(upload.getvalue())
        result = parse_infrastructure(
            sorted(Path(folder).iterdir()), name=name.strip() or "infrastructure"
        )
    report = result.validation
    left, middle, right = st.columns(3)
    left.metric("Validation", report.status.replace("_", " ").title())
    middle.metric("Topology", "Ready" if report.digital_twin_readiness.ready else "Blocked")
    right.metric("Small copy", "Ready" if report.builder_readiness.ready else "Blocked")
    for error in report.errors:
        st.error(error)
    st.caption(
        f"{len(result.components)} components · "
        f"{len(result.connections)} connections · "
        f"{len(result.performance_profiles)} performance profiles"
    )
    if result.components:
        st.dataframe(
            [
                {
                    "Component": component.id,
                    "Type": component.type,
                    "Image": component.image,
                    "Replicas": component.replicas.desired,
                    "Build status": report.builder_readiness.components[component.id],
                }
                for component in result.components
            ],
            hide_index=True,
        )
    if report.warnings:
        with st.expander(f"Review {len(report.warnings)} findings"):
            for warning in report.warnings:
                st.text(warning)
    st.download_button(
        "Download infrastructure.json",
        result.model_dump_json(indent=2),
        "infrastructure.json",
        "application/json",
    )
    with st.expander("Normalized JSON"):
        st.json(result.model_dump(mode="json"), expanded=False)


render()
