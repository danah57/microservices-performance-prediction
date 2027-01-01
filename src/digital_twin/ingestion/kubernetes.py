"""Extract components and dependencies from Kubernetes manifests.

Supports Deployments, StatefulSets and Services. Manifests describe what is configured, not
how fast the application runs, so no performance values are produced here. Anything that could
not be determined is reported in the component's notes.
"""

import re
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

from digital_twin.contracts import InfrastructureComponent

WORKLOAD_KINDS = {"Deployment", "StatefulSet"}
DATABASE_IMAGES = {"postgres", "postgresql", "mysql", "mariadb", "mongo", "mongodb"}
HOST_VARIABLE = re.compile(r"(^|_)(HOST|HOSTNAME|ADDR|ADDRESS|ENDPOINT|SERVER|URL|URI)$", re.I)
QUANTITY = re.compile(r"^(\d+(?:\.\d+)?)(m|[KMGT]i|[kMGT])?$")
MULTIPLIERS = {
    None: Decimal(1),
    "m": Decimal("0.001"),
    "k": Decimal(10**3),
    "M": Decimal(10**6),
    "G": Decimal(10**9),
    "T": Decimal(10**12),
    "Ki": Decimal(2**10),
    "Mi": Decimal(2**20),
    "Gi": Decimal(2**30),
    "Ti": Decimal(2**40),
}


def _quantity(value: Any) -> Decimal:
    match = QUANTITY.match(str(value))
    if match is None:
        raise ValueError(f"Unsupported Kubernetes quantity: {value!r}")
    return Decimal(match.group(1)) * MULTIPLIERS[match.group(2)]


def _documents(path: Path) -> Iterator[dict[str, Any]]:
    files = sorted([*path.glob("*.yaml"), *path.glob("*.yml")]) if path.is_dir() else [path]
    for file in files:
        with file.open("r", encoding="utf-8") as handle:
            for document in yaml.safe_load_all(handle):
                if document is None:
                    continue
                if not isinstance(document, dict):
                    raise ValueError(f"Expected a Kubernetes object in {file}")
                if document.get("kind") == "List":
                    yield from document.get("items") or []
                else:
                    yield document


def _namespace(document: dict[str, Any]) -> str:
    return document["metadata"].get("namespace", "default")


def _resource(containers: list[dict[str, Any]], resource: str, notes: list[str]) -> Decimal | None:
    """Sum a resource over the pod's containers, preferring limits over requests."""
    total = Decimal(0)
    for container in containers:
        resources = container.get("resources") or {}
        value = (resources.get("limits") or {}).get(resource)
        if value is None:
            value = (resources.get("requests") or {}).get(resource)
            if value is None:
                notes.append(f"{container['name']}: no {resource} limit or request; using default")
                return None
            notes.append(f"{container['name']}: no {resource} limit; using its request")
        total += _quantity(value)
    return total


def _requested(containers: list[dict[str, Any]], resource: str) -> Decimal | None:
    """Sum the pod's requests, or None if any container does not state one."""
    values = [
        ((item.get("resources") or {}).get("requests") or {}).get(resource) for item in containers
    ]
    return None if None in values else sum(map(_quantity, values), Decimal(0))


def _target_host(name: str, value: str) -> str | None:
    if "://" in value:
        return urlsplit(value).hostname
    return value.split(":")[0].lower() if HOST_VARIABLE.search(name) else None


def _resolve(
    host: str, namespace: str, targets: dict[tuple[str, str], str]
) -> str | None:
    """Map an in-cluster DNS name to a workload; external hosts return None."""
    labels = host.split(".")
    if len(labels) == 1:
        return targets.get((namespace, labels[0]))
    if len(labels) == 2 or labels[2] == "svc":
        return targets.get((labels[1], labels[0]))
    return None


def load_kubernetes_manifests(path: str | Path) -> list[InfrastructureComponent]:
    """Load one manifest file, or every YAML file directly inside a directory."""
    documents = list(_documents(Path(path)))
    workloads = [item for item in documents if item.get("kind") in WORKLOAD_KINDS]
    if not workloads:
        raise ValueError(f"No Deployment or StatefulSet found in {path}")

    names = [item["metadata"]["name"] for item in workloads]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise ValueError(f"Duplicate workload names are not supported: {duplicates}")

    # Service DNS name -> the workload whose pods it selects.
    targets: dict[tuple[str, str], str] = {}
    for service in (item for item in documents if item.get("kind") == "Service"):
        selector = (service.get("spec") or {}).get("selector") or {}
        for workload in workloads:
            labels = workload["spec"]["template"].get("metadata", {}).get("labels") or {}
            same_namespace = _namespace(service) == _namespace(workload)
            if selector and same_namespace and selector.items() <= labels.items():
                key = (_namespace(service), service["metadata"]["name"])
                targets[key] = workload["metadata"]["name"]

    components = []
    for workload in workloads:
        name = workload["metadata"]["name"]
        containers = workload["spec"]["template"]["spec"]["containers"]
        notes: list[str] = []
        evidence: dict[str, str] = {}
        for container in containers:
            if container.get("envFrom"):
                notes.append(f"{container['name']}: envFrom not inspected for dependencies")
            for variable in container.get("env") or []:
                if "valueFrom" in variable:
                    notes.append(f"{variable['name']}: valueFrom not inspected for dependencies")
                    continue
                host = _target_host(variable["name"], str(variable.get("value", "")))
                target = _resolve(host, _namespace(workload), targets) if host else None
                if target and target != name:
                    evidence.setdefault(target, f"environment variable {variable['name']}")

        images = {
            str(item.get("image", "")).split("@")[0].split("/")[-1].split(":")[0]
            for item in containers
        }
        cpu = _resource(containers, "cpu", notes)
        memory = _resource(containers, "memory", notes)
        cpu_request = _requested(containers, "cpu")
        memory_request = _requested(containers, "memory")
        components.append(
            InfrastructureComponent(
                name=name,
                kind="database" if images & DATABASE_IMAGES else "application",
                images=[item["image"] for item in containers if item.get("image")],
                cpu_request_millicores=None if cpu_request is None else int(cpu_request * 1000),
                memory_request_mb=None if memory_request is None else int(memory_request / 2**20),
                replicas=workload["spec"].get("replicas", 1),
                cpu_limit_millicores=None if cpu is None else int(cpu * 1000),
                memory_limit_mb=None if memory is None else int(memory / 2**20),
                depends_on=sorted(evidence),
                dependency_evidence=evidence,
                notes=notes,
            )
        )
    return components
