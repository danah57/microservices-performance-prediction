
import pandas as pd
import streamlit as st
from components.ui import load_css, render_header
from services.infrastructure_parser import parse_infrastructure_files

st.set_page_config(
    page_title="Infrastructure | InfraTwin AI",
    page_icon="🏗️",
    layout="wide"
)

load_css()

render_header(
    "Infrastructure Configuration",
    "Upload and combine infrastructure files to build your digital twin."
)

st.divider()


# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

if "infrastructure_uploads" not in st.session_state:
    st.session_state["infrastructure_uploads"] = {}

if "infrastructure_model" not in st.session_state:
    st.session_state["infrastructure_model"] = None


# --------------------------------------------------
# FILE UPLOAD
# --------------------------------------------------

st.subheader("Infrastructure Files")

st.write(
    "Upload one or multiple infrastructure files. "
    "You can also add more files later to the same project."
)

st.info(
    "Supported formats: Kubernetes YAML, Docker Compose YAML, "
    "and Dockerfiles. You can combine these formats."
)

uploaded_files = st.file_uploader(
    "Choose infrastructure files",
    accept_multiple_files=True,
    key="infrastructure_file_uploader",
    help=(
        "Select one or more .yaml, .yml, or Dockerfile files. "
        "You can upload files in multiple batches."
    )
)

col1, col2 = st.columns([1, 1])

with col1:
    add_files = st.button(
        "Add and Process Files",
        type="primary",
        use_container_width=True
    )

with col2:
    clear_project = st.button(
        "Clear Uploaded Infrastructure",
        use_container_width=True
    )


# --------------------------------------------------
# PROCESS UPLOADED FILES
# --------------------------------------------------

if clear_project:

    st.session_state["infrastructure_uploads"] = {}
    st.session_state["infrastructure_model"] = None

    st.success("Infrastructure files cleared.")
    st.rerun()


if add_files:

    if not uploaded_files:

        st.warning("Please select at least one file.")

    else:

        for file in uploaded_files:

            # Use filename as the identifier.
            # Uploading the same filename again replaces its previous version.
            st.session_state["infrastructure_uploads"][
                file.name
            ] = file

        all_files = list(
            st.session_state["infrastructure_uploads"].values()
        )

        model = parse_infrastructure_files(all_files)

        st.session_state["infrastructure_model"] = model

        st.success(
            f"Processed {len(all_files)} infrastructure file(s)."
        )


# --------------------------------------------------
# CURRENT PROJECT FILES
# --------------------------------------------------

st.divider()

st.subheader("Project Infrastructure Files")

saved_files = st.session_state["infrastructure_uploads"]

if not saved_files:

    st.info("No infrastructure files uploaded yet.")

else:

    st.write(f"**Total uploaded files: {len(saved_files)}**")

    for filename in list(saved_files):

        file_col, action_col = st.columns([5, 1])

        with file_col:
            st.write(f"📄 {filename}")

        with action_col:

            if st.button(
                "Remove",
                key=f"remove_{filename}"
            ):

                saved_files.pop(filename)

                if saved_files:

                    model = parse_infrastructure_files(
                        list(saved_files.values())
                    )

                    st.session_state["infrastructure_model"] = model

                else:

                    st.session_state["infrastructure_model"] = None

                st.rerun()


# --------------------------------------------------
# INFRASTRUCTURE MODEL
# --------------------------------------------------

model = st.session_state["infrastructure_model"]

if model is not None:

    st.divider()

    st.subheader("Infrastructure Overview")

    kubernetes_resources = model["kubernetes_resources"]
    compose_services = model["compose_services"]
    dockerfiles = model["dockerfiles"]

    deployment_resources = [
        resource for resource in kubernetes_resources
        if resource["kind"] in [
            "Deployment",
            "StatefulSet",
            "DaemonSet"
        ]
    ]

    kubernetes_services = [
        resource for resource in kubernetes_resources
        if resource["kind"] == "Service"
    ]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Kubernetes Resources",
        len(kubernetes_resources)
    )

    col2.metric(
        "Docker Compose Services",
        len(compose_services)
    )

    col3.metric(
        "Dockerfiles",
        len(dockerfiles)
    )

    col4.metric(
        "Total Files",
        len(model["files"])
    )

    # --------------------------------------------------
    # WARNINGS AND ERRORS
    # --------------------------------------------------

    if model["warnings"]:

        st.warning("Some files require attention.")

        for warning in model["warnings"]:
            st.write(f"• {warning}")

    if model["errors"]:

        st.error("Some files could not be parsed.")

        for error in model["errors"]:
            st.write(f"• {error}")

    # --------------------------------------------------
    # KUBERNETES DETAILS
    # --------------------------------------------------

    if kubernetes_resources:

        st.divider()

        st.subheader("Kubernetes Resources")

        resources_table = []

        for resource in kubernetes_resources:

            resources_table.append({
                "Name": resource["name"],
                "Kind": resource["kind"],
                "Namespace": resource["namespace"],
                "Source File": resource["source_file"]
            })

        st.dataframe(
            pd.DataFrame(resources_table),
            use_container_width=True,
            hide_index=True
        )

        if deployment_resources:

            st.markdown("#### Workloads and Containers")

            deployment_table = []

            for deployment in deployment_resources:

                for container in deployment.get("containers", []):

                    deployment_table.append({
                        "Workload": deployment["name"],
                        "Kind": deployment["kind"],
                        "Namespace": deployment["namespace"],
                        "Replicas": deployment.get("replicas", 1),
                        "Container": container.get("name"),
                        "Image": container.get("image"),
                        "CPU Request": container.get(
                            "requests", {}
                        ).get("cpu"),
                        "CPU Limit": container.get(
                            "limits", {}
                        ).get("cpu"),
                        "Memory Request": container.get(
                            "requests", {}
                        ).get("memory"),
                        "Memory Limit": container.get(
                            "limits", {}
                        ).get("memory"),
                        "Source File": deployment["source_file"]
                    })

            st.dataframe(
                pd.DataFrame(deployment_table),
                use_container_width=True,
                hide_index=True
            )

        if kubernetes_services:

            st.markdown("#### Kubernetes Services")

            service_table = []

            for service in kubernetes_services:

                service_table.append({
                    "Service": service["name"],
                    "Namespace": service["namespace"],
                    "Type": service.get("service_type"),
                    "Selector": str(service.get("selector", {})),
                    "Ports": str(service.get("ports", [])),
                    "Source File": service["source_file"]
                })

            st.dataframe(
                pd.DataFrame(service_table),
                use_container_width=True,
                hide_index=True
            )

    # --------------------------------------------------
    # DOCKER COMPOSE DETAILS
    # --------------------------------------------------

    if compose_services:

        st.divider()

        st.subheader("Docker Compose Services")

        compose_table = []

        for service in compose_services:

            compose_table.append({
                "Service": service["name"],
                "Image": service.get("image"),
                "Build": str(service.get("build")),
                "Replicas": service.get("replicas"),
                "Ports": str(service.get("ports", [])),
                "Dependencies": str(service.get("depends_on", [])),
                "Networks": str(service.get("networks", [])),
                "CPU Limit": service.get("cpu_limit"),
                "Memory Limit": service.get("memory_limit"),
                "Source File": service["source_file"]
            })

        st.dataframe(
            pd.DataFrame(compose_table),
            use_container_width=True,
            hide_index=True
        )

    # --------------------------------------------------
    # DOCKERFILE DETAILS
    # --------------------------------------------------

    if dockerfiles:

        st.divider()

        st.subheader("Dockerfile Details")

        for dockerfile in dockerfiles:

            with st.expander(
                f"Dockerfile: {dockerfile['filename']}"
            ):

                st.write(
                    "**Base Images:**",
                    ", ".join(dockerfile["base_images"])
                    if dockerfile["base_images"] else "Not defined"
                )

                st.write(
                    "**Exposed Ports:**",
                    ", ".join(dockerfile["exposed_ports"])
                    if dockerfile["exposed_ports"] else "Not defined"
                )

                st.write(
                    "**Working Directory:**",
                    dockerfile["workdir"] or "Not defined"
                )

                st.write(
                    "**Environment Variable Names:**",
                    ", ".join(
                        dockerfile["environment_variables"]
                    ) or "Not defined"
                )

                st.write(
                    "**Entrypoint:**",
                    dockerfile["entrypoint"] or "Not defined"
                )

                st.write("**Commands:**")

                if dockerfile["commands"]:

                    for command in dockerfile["commands"]:
                        st.code(command)

                else:
                    st.write("No CMD instruction found.")

    # --------------------------------------------------
    # INFRASTRUCTURE TOPOLOGY
    # --------------------------------------------------

    st.divider()

    st.subheader("Infrastructure Topology")

    graph_lines = [
        "digraph Infrastructure {",
        'rankdir="LR";',
        'node [shape=box, style="rounded,filled", '
        'fontname="Arial"];',
        'edge [color="#64748B"];'
    ]

    # Kubernetes workload nodes
    for index, deployment in enumerate(deployment_resources):

        node_id = f"k8s_workload_{index}"

        label = (
            f"{deployment['name']}\\n"
            f"{deployment['kind']}\\n"
            f"Replicas: {deployment.get('replicas', 1)}"
        )

        graph_lines.append(
            f'"{node_id}" [label="{label}", '
            'fillcolor="#DBEAFE"];'
        )

    # Kubernetes Service nodes
    for index, service in enumerate(kubernetes_services):

        node_id = f"k8s_service_{index}"

        graph_lines.append(
            f'"{node_id}" [label="{service["name"]}\\nService", '
            'fillcolor="#DCFCE7"];'
        )

        selector = service.get("selector", {})

        for workload_index, deployment in enumerate(
            deployment_resources
        ):

            labels = deployment.get("pod_labels", {})

            if (
                deployment["namespace"] == service["namespace"]
                and selector
                and all(
                    labels.get(key) == value
                    for key, value in selector.items()
                )
            ):

                graph_lines.append(
                    f'"{node_id}" -> "k8s_workload_{workload_index}";'
                )

    # Docker Compose nodes
    for index, service in enumerate(compose_services):

        node_id = f"compose_{index}"

        graph_lines.append(
            f'"{node_id}" [label="{service["name"]}\\nCompose", '
            'fillcolor="#FEF3C7"];'
        )

    # Docker Compose dependency edges
    compose_name_to_id = {
        service["name"]: f"compose_{index}"
        for index, service in enumerate(compose_services)
    }

    for service in compose_services:

        dependencies = service.get("depends_on", [])

        if isinstance(dependencies, dict):
            dependencies = list(dependencies.keys())

        elif isinstance(dependencies, str):
            dependencies = [dependencies]

        for dependency in dependencies:

            if dependency in compose_name_to_id:

                graph_lines.append(
                    f'"{compose_name_to_id[service["name"]]}" '
                    f'-> "{compose_name_to_id[dependency]}";'
                )

    graph_lines.append("}")

    if deployment_resources or kubernetes_services or compose_services:

        st.graphviz_chart(
            "\n".join(graph_lines),
            use_container_width=True
        )

        st.caption(
            "Blue: Kubernetes workloads | Green: Kubernetes Services | "
            "Yellow: Docker Compose services. "
            "Edges represent detected selector matches or explicit "
            "Compose dependencies."
        )

    else:

        st.info(
            "No topology nodes were found in the uploaded files."
        )

    # --------------------------------------------------
    # SHARED MODEL STATUS
    # --------------------------------------------------

    st.divider()

    st.subheader("Digital Twin Input Status")

    st.success(
        "Infrastructure model is available in session state "
        "and can be accessed by the Simulation page."
    )

    st.write("Model sections:")

    st.write("- Kubernetes resources")
    st.write("- Docker Compose services")
    st.write("- Dockerfile build information")
    st.write("- Source file references")

else:

    st.info(
        "Upload and process infrastructure files to build your "
        "project's infrastructure model."
    )
