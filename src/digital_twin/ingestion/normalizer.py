"""Resolve cross-file evidence, normalize units and attach field provenance."""

import posixpath
import re
from decimal import Decimal

from .kubernetes_parser import WORKLOADS, identity
from .models import Component, Connection, Network, Volume

TYPES = {
    "database": {
        "postgres",
        "postgresql",
        "mysql",
        "mariadb",
        "mongo",
        "mongodb",
        "database",
        "db",
    },
    "cache": {"redis", "memcached", "cache", "valkey"},
    "frontend": {"frontend", "web", "ui"},
    "backend": {"backend", "api"},
    "application": {"app", "application"},
    "message_broker": {"kafka", "rabbitmq", "nats"},
    "monitoring": {"grafana", "prometheus", "alertmanager", "jaeger"},
    "load_balancer": {"haproxy", "traefik"},
    "storage": {"minio"},
}


def _classify(part):
    if part.source.resource_kind in {"Ingress", "Service"}:
        return (
            "load_balancer"
            if part.source.resource_kind == "Ingress"
            or part.values.get("platform_specific_config", {}).get("type") == "LoadBalancer"
            else "other"
        )
    image = (part.values.get("image") or "").split("@")[0].split("/")[-1].split(":")[0]
    for label in (image, part.name):
        for kind, words in TYPES.items():
            if label.lower() in words:
                return kind
    return "other"


def _quantity(raw, cpu, compose):
    match = re.fullmatch(r"(\d+(?:\.\d+)?|\.\d+)([a-zA-Z]*)", str(raw))
    if not match:
        raise ValueError("Unsupported quantity")
    amount, unit = match.groups()
    if cpu:
        factor = {"": 1000, "m": 1, "u": 0.001, "n": 0.000001}[unit]
        return float(Decimal(amount) * Decimal(str(factor)))
    if unit in {"", "b", "B"}:
        return int(Decimal(amount))
    if not re.fullmatch("[kKMGTPE]i?", unit) and not (
        compose and re.fullmatch("[kmgtpe]i?b?", unit.lower())
    ):
        raise ValueError("Unsupported unit")
    base = 1024 if compose or "i" in unit else 1000
    return int(Decimal(amount) * base ** ("KMGTPE".index(unit[0].upper()) + 1))


def _resources(part):
    data = part.values.pop("resources", {})
    part.values["resources"] = {"limits": {}, "requests": {}}
    for group in ("requests", "limits"):
        for key, normalized in (
            ("cpu", "cpu_millicores"),
            ("cpus", "cpu_millicores"),
            ("memory", "memory_bytes"),
            ("storage", "storage_bytes"),
            ("ephemeral-storage", "storage_bytes"),
        ):
            value = data.get(group, {}).get(key)
            if value is None:
                continue
            raw = f"resources.{group}.{key}"
            dst = f"resources.{group}.{normalized}"
            ref = part.sources.pop(raw, None) or part.source.at(
                part.sources["resources"].property_path + f".{group}.{key}"
            )
            try:
                number = _quantity(value, key.startswith("cpu"), part.platform == "docker_compose")
            except (KeyError, ValueError, OverflowError):
                part.blockers.append(f"Resolve {raw} before applying resource limits")
                part.sources[dst] = ref.at(ref.property_path, "unknown")
                continue
            part.values.setdefault("resources", {}).setdefault(group, {})[normalized] = number
            part.sources[dst] = ref


def _build(part, out):
    build = part.values.get("build")
    if not build:
        return
    path = posixpath.normpath(
        posixpath.join(
            posixpath.dirname(part.source.source_file),
            build.get("context", "."),
            build.get("dockerfile", "Dockerfile"),
        )
    )
    build["resolved_dockerfile"] = path
    part.sources["build.resolved_dockerfile"] = part.sources["build"].at(
        part.sources["build"].property_path, "inferred"
    )
    stages = out.builds.get(path)
    if not stages:
        part.blockers.append(
            "Dockerfile not supplied; provide build inputs or confirm a prebuilt image"
        )
        return
    target = build.get("target")
    stage = next((s for s in stages if s["stage"] == target), None) if target else stages[-1]
    if not stage:
        part.blockers.append("Build target is missing in Dockerfile")
        return
    src = stage["source_metadata"]
    build["base_image"] = stage["base_image"]
    part.sources["build.base_image"] = src.at(stage["property_sources"]["base_image"])
    for key in ("command", "entrypoint"):
        if key == "command" and "entrypoint" in part.values:
            continue
        if key not in part.values and stage[key] is not None:
            part.values[key] = stage[key]
            part.sources[key] = src.at(stage["property_sources"][key])
    for endpoint in stage["exposed_ports"]:
        ports = part.values.setdefault("ports", [])
        if not any(
            p.get("target") == endpoint["target"]
            and p.get("protocol", "tcp") == endpoint["protocol"]
            for p in ports
        ):
            part.sources[f"ports[{len(ports)}]"] = src.at(endpoint["property_path"])
            ports.append({"target": endpoint["target"], "protocol": endpoint["protocol"]})
    if "ports" in part.values and "ports" not in part.sources:
        part.sources["ports"] = src
    part.blockers.append("Confirm the isolated build context and its files are available")


def _index(out):
    workloads = [p for p in out.parts if p.source.resource_kind in WORKLOADS]
    parts = {}
    for p in out.parts:
        if p.id in parts:
            out.errors.append(f"Duplicate component {p.id}")
            continue
        if p.platform == "docker_compose":
            matches = [k for k in workloads if k.name == p.name]
            if matches:
                out.blockers.append(
                    f"{p.id}: Kubernetes takes precedence; review overlap in {p.source.source_file}"
                )
                continue
        parts[p.id] = p
    seen = set()
    for record in out.records:
        if record["id"] in seen:
            out.errors.append("Duplicate definition " + record["id"])
        seen.add(record["id"])
        source = record["source_metadata"]
        if source.resource_kind == "NetworkPolicy":
            out.blockers.append(f"{record['id']}: verify test network isolation and policy support")
        if source.resource_kind != "HorizontalPodAutoscaler":
            continue
        cfg = record["configuration"]
        ref = cfg.get("scaleTargetRef") or {}
        part = parts.get(identity(record["namespace"], ref.get("kind"), ref.get("name")))
        if not part or "scaling" in part.values:
            out.blockers.append(f"{record['id']}: missing or ambiguous autoscaling target")
            continue
        part.values["scaling"] = cfg
        part.sources["scaling"] = source.at("spec")
        for src, dest in (("minReplicas", "minimum"), ("maxReplicas", "maximum")):
            if src in cfg:
                part.values.setdefault("replicas", {})[dest] = cfg[src]
                part.sources["replicas." + dest] = source.at("spec." + src)
    return parts


def _resolve(part, host, parts):
    if host in parts:
        return parts[host]
    if part.platform == "docker_compose":
        return parts.get("compose:" + host)
    labels = host.rstrip(".").split(".")
    if len(labels) > 2 and labels[2:] not in (["svc"], ["svc", "cluster", "local"]):
        return None
    ns = labels[1] if len(labels) > 1 else part.id.split(":")[1]
    return parts.get(identity(ns, "Service", labels[0]))


def _edges(part, parts, model):
    if part.source.resource_kind == "Service":
        selector = part.values.get("platform_specific_config", {}).get("selector")
        for other in parts.values():
            if (
                selector
                and other.source.resource_kind in WORKLOADS
                and other.id.split(":")[1] == part.id.split(":")[1]
                and selector.items() <= other.values["platform_specific_config"]["labels"].items()
            ):
                part.link(other.id, "routes_to", "spec.selector", method="inferred")
        if not part.links:
            part.blockers.append("Service has no matched workload; provide an isolated substitute")
    seen = set()
    for host, relation, src, proto, port in part.links:
        target = _resolve(part, host, parts)
        if not target:
            part.blockers.append(
                f"Unresolved dependency at {src.property_path}; use a test substitute"
            )
            continue
        if (
            part.platform == "docker_compose"
            and relation == "connects_to"
            and not (set(part.values.get("networks", [])) & set(target.values.get("networks", [])))
        ):
            part.blockers.append("No shared network for " + target.id)
        key = (target.id, relation, proto, port)
        if key in seen:
            continue
        seen.add(key)
        model.connections.append(
            Connection(
                id=f"edge:{len(model.connections) + 1}",
                source=part.id,
                target=target.id,
                relationship=relation,
                protocol=proto,
                port=port,
                discovery_method=src.discovery_method,
                source_metadata=src,
            )
        )


def _component(part, out):
    _resources(part)
    _build(part, out)
    kind = _classify(part)
    part.sources["type"] = part.source.at(
        part.sources.get("image", part.source).property_path,
        "inferred" if kind != "other" else "unknown",
    )
    part.sources["name"] = part.source.at(
        "metadata.name" if part.platform == "kubernetes" else part.source.property_path
    )
    for i, port in enumerate(part.values.get("ports", [])):
        prefix = f"ports[{i}]"
        ref = part.sources.get(prefix, part.sources["ports"])
        if "protocol" not in port:
            port["protocol"] = "tcp"
            part.sources[prefix + ".protocol"] = ref.at(ref.property_path, "defaulted")
    if "replicas" in part.sources:
        part.sources["replicas.desired"] = part.sources["replicas"]
    c = Component(
        id=part.id,
        name=part.name,
        platform=part.platform,
        type=kind,
        source_metadata=part.source,
        property_sources=part.sources,
        **part.values,
    )
    for field, value in c.model_dump(exclude={"source_metadata", "property_sources"}).items():
        if field in {"resources", "replicas"}:
            continue
        if field not in c.property_sources:
            status = "unknown" if value is None or value == [] or value == {} else "inferred"
            c.property_sources[field] = part.source.at(part.source.property_path, status)
    for key in ("desired", "minimum", "maximum"):
        c.property_sources.setdefault("replicas." + key, part.source.at("$", "unknown"))
    for group, values in c.resources.items():
        for key in type(values).model_fields:
            c.property_sources.setdefault(
                f"resources.{group}.{key}", part.source.at("$", "unknown")
            )
    return c


def _unique(items, cls, out):
    index = {}
    for item in items:
        if item["id"] in index:
            out.errors.append("Duplicate definition " + item["id"])
        else:
            index[item["id"]] = cls(**item)
    return index


def _attach(c, part, networks, volumes):
    for uid in c.networks:
        if uid not in networks:
            if uid != "compose:default":
                part.blockers.append("Missing network definition " + uid)
                continue
            networks[uid] = Network(
                id=uid,
                name="default",
                source_metadata=c.property_sources["networks"].at("networks", "defaulted"),
            )
        network = networks[uid]
        network.property_sources[f"members[{len(network.members)}]"] = c.property_sources[
            "networks"
        ]
        network.members.append(c.id)
    pod = {v["name"]: v for v in c.platform_specific_config.get("pod_volumes", [])}
    for i, m in enumerate(c.volumes):
        path = m.get("target") or m.get("mountPath")
        if c.platform == "kubernetes":
            v = pod.get(m["name"], {})
            if v.get("emptyDir"):
                uid = c.id + ":emptyDir:" + m["name"]
                volumes[uid] = Volume(
                    id=uid,
                    name=m["name"],
                    type="emptyDir",
                    persistent=False,
                    source_metadata=part.source.at("spec.template.spec.volumes"),
                )
            elif v.get("persistentVolumeClaim"):
                uid = identity(
                    c.id.split(":")[1], "PersistentVolumeClaim", v["persistentVolumeClaim"]
                )
            else:
                part.blockers.append("Review volume source and test configuration for " + m["name"])
                continue
        elif m.get("type") == "volume" and m.get("source"):
            uid = "compose:" + m["source"]
        else:
            part.blockers.append("Review local mount or anonymous volume isolation")
            continue
        m["volume_id"] = uid
        if uid not in volumes or not path:
            part.blockers.append("Missing volume definition or mount path for " + uid)
            continue
        volume = volumes[uid]
        volume.property_sources[f"mount_paths[{len(volume.mount_paths)}]"] = part.source.at(
            c.property_sources["volumes"].property_path + f"[{i}]"
        )
        volume.mount_paths.append(path)
        if volume.persistent:
            part.blockers.append("Define isolated persistent storage for " + uid)


def normalize(out, model):
    parts = _index(out)
    networks = _unique(out.networks, Network, out)
    volumes = _unique(out.volumes, Volume, out)
    for v in volumes.values():
        if v.type in {"PersistentVolume", "PersistentVolumeClaim"}:
            ref = v.source_metadata
            path = (
                "spec.capacity.storage"
                if v.type == "PersistentVolume"
                else "spec.resources.requests.storage"
            )
            v.property_sources["capacity"] = ref.at(path, "explicit" if v.capacity else "unknown")
            v.property_sources["access_mode"] = ref.at(
                "spec.accessModes", "explicit" if v.access_mode else "unknown"
            )
    for p in parts.values():
        _edges(p, parts, model)
        component = _component(p, out)
        _attach(component, p, networks, volumes)
        model.components.append(component)
    model.volumes = list(volumes.values())
    model.networks = list(networks.values())
    model.deployment_metadata.update(
        kubernetes_resources=[r for r in out.records if r["id"].startswith("k8s:")],
        compose_references=[r for r in out.records if r["id"].startswith("compose:")],
        dockerfiles=out.builds,
        environment_files=out.env_files,
    )
    return parts
