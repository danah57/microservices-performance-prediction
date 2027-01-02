
import yaml


def parse_dockerfile(content, filename):
    """Extract information defined in a Dockerfile."""

    lines = content.splitlines()

    dockerfile = {
        "filename": filename,
        "base_images": [],
        "exposed_ports": [],
        "workdir": None,
        "commands": [],
        "entrypoint": None,
        "environment_variables": []
    }

    for line in lines:
        line = line.strip()

        if not line or line.startswith("#"):
            continue

        instruction = line.split(maxsplit=1)
        command = instruction[0].upper()

        argument = instruction[1] if len(instruction) > 1 else ""

        if command == "FROM":
            # Ignore optional FROM flags such as --platform.
            parts = argument.split()
            if parts:
                dockerfile["base_images"].append(parts[-1])

        elif command == "EXPOSE":
            dockerfile["exposed_ports"].extend(argument.split())

        elif command == "WORKDIR":
            dockerfile["workdir"] = argument

        elif command == "CMD":
            dockerfile["commands"].append(argument)

        elif command == "ENTRYPOINT":
            dockerfile["entrypoint"] = argument

        elif command == "ENV":
            # Capture variable names without storing their values.
            if "=" in argument:
                for item in argument.split():
                    if "=" in item:
                        dockerfile["environment_variables"].append(
                            item.split("=", 1)[0]
                        )
            else:
                parts = argument.split()
                if parts:
                    dockerfile["environment_variables"].append(parts[0])

    return dockerfile


def parse_kubernetes_resource(resource, filename):
    """Extract relevant information from a Kubernetes resource."""

    if not isinstance(resource, dict):
        return None

    kind = resource.get("kind")
    metadata = resource.get("metadata") or {}
    spec = resource.get("spec") or {}

    result = {
        "name": metadata.get("name", "unnamed"),
        "kind": kind,
        "namespace": metadata.get("namespace", "default"),
        "source_file": filename
    }

    if kind in ["Deployment", "StatefulSet", "DaemonSet"]:
        template = spec.get("template") or {}
        template_metadata = template.get("metadata") or {}
        template_spec = template.get("spec") or {}

        containers = []

        for container in template_spec.get("containers", []):
            resources = container.get("resources") or {}

            containers.append({
                "name": container.get("name"),
                "image": container.get("image"),
                "ports": container.get("ports", []),
                "requests": resources.get("requests", {}),
                "limits": resources.get("limits", {})
            })

        result.update({
            "replicas": spec.get("replicas", 1),
            "selector": (
                spec.get("selector", {}).get("matchLabels", {})
            ),
            "pod_labels": template_metadata.get("labels", {}),
            "containers": containers
        })

    elif kind == "Service":
        result.update({
            "selector": spec.get("selector", {}),
            "ports": spec.get("ports", []),
            "service_type": spec.get("type", "ClusterIP")
        })

    elif kind == "PersistentVolumeClaim":
        result.update({
            "storage": spec.get("resources", {})
                .get("requests", {})
                .get("storage"),
            "access_modes": spec.get("accessModes", [])
        })

    elif kind == "PersistentVolume":
        result.update({
            "capacity": spec.get("capacity", {}),
            "access_modes": spec.get("accessModes", [])
        })

    else:
        result["spec"] = spec

    return result


def parse_docker_compose(data, filename):
    """Extract services and infrastructure details from Compose YAML."""

    services = []

    compose_services = data.get("services", {})

    if not isinstance(compose_services, dict):
        return services

    for service_name, config in compose_services.items():

        if not isinstance(config, dict):
            continue

        build = config.get("build")

        if isinstance(build, dict):
            build_details = build
        elif isinstance(build, str):
            build_details = {"context": build}
        else:
            build_details = None

        deploy = config.get("deploy") or {}
        resources = deploy.get("resources") or {}

        reservations = resources.get("reservations") or {}
        limits = resources.get("limits") or {}

        services.append({
            "name": service_name,
            "type": "Docker Compose Service",
            "image": config.get("image"),
            "build": build_details,
            "replicas": deploy.get("replicas", 1),
            "ports": config.get("ports", []),
            "environment": list(
                (config.get("environment") or {}).keys()
            ) if isinstance(config.get("environment"), dict)
            else config.get("environment", []),
            "volumes": config.get("volumes", []),
            "networks": config.get("networks", []),
            "depends_on": config.get("depends_on", []),
            "cpu_reservation": reservations.get("cpus"),
            "memory_reservation": reservations.get("memory"),
            "cpu_limit": limits.get("cpus"),
            "memory_limit": limits.get("memory"),
            "source_file": filename
        })

    return services


def parse_infrastructure_files(uploaded_files):
    """
    Parse multiple Kubernetes YAML, Docker Compose and Dockerfile uploads.

    Returns one combined infrastructure model.
    """

    model = {
        "files": [],
        "kubernetes_resources": [],
        "compose_services": [],
        "dockerfiles": [],
        "warnings": [],
        "errors": []
    }

    for uploaded_file in uploaded_files:

        filename = uploaded_file.name
        lower_name = filename.lower()

        try:
            content = uploaded_file.getvalue().decode("utf-8-sig")

            model["files"].append(filename)

            # Dockerfile detection
            if (
                lower_name == "dockerfile"
                or lower_name.startswith("dockerfile.")
                or lower_name.endswith(".dockerfile")
            ):
                parsed = parse_dockerfile(content, filename)
                model["dockerfiles"].append(parsed)
                continue

            # YAML detection
            if lower_name.endswith((".yaml", ".yml")):

                documents = list(yaml.safe_load_all(content))

                valid_documents = [
                    document for document in documents
                    if isinstance(document, dict)
                ]

                # Kubernetes manifest detection
                kubernetes_documents = [
                    document for document in valid_documents
                    if document.get("apiVersion")
                    and document.get("kind")
                ]

                if kubernetes_documents:

                    for document in kubernetes_documents:

                        if document.get("kind") == "List":
                            for item in document.get("items", []):
                                parsed = parse_kubernetes_resource(
                                    item, filename
                                )
                                if parsed:
                                    model["kubernetes_resources"].append(
                                        parsed
                                    )
                        else:
                            parsed = parse_kubernetes_resource(
                                document, filename
                            )
                            if parsed:
                                model["kubernetes_resources"].append(
                                    parsed
                                )

                    continue

                # Docker Compose detection
                compose_documents = [
                    document for document in valid_documents
                    if isinstance(document.get("services"), dict)
                ]

                if compose_documents:

                    for document in compose_documents:
                        model["compose_services"].extend(
                            parse_docker_compose(document, filename)
                        )

                    continue

                model["warnings"].append(
                    f"{filename}: No recognized Kubernetes or "
                    "Docker Compose structure found."
                )
                continue

            model["warnings"].append(
                f"{filename}: Unsupported file format."
            )

        except UnicodeDecodeError:
            model["errors"].append(
                f"{filename}: File could not be decoded as UTF-8."
            )

        except yaml.YAMLError as error:
            model["errors"].append(
                f"{filename}: Invalid YAML - {error}"
            )

        except Exception as error:
            model["errors"].append(
                f"{filename}: {str(error)}"
            )

    return model
