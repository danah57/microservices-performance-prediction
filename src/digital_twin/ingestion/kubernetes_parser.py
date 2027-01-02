"""Extract Kubernetes evidence without contacting a cluster."""

from .evidence import Part, clean, command
from .models import Source

WORKLOADS = {"Deployment", "StatefulSet", "DaemonSet"}
AUXILIARY = {"ConfigMap", "HorizontalPodAutoscaler", "NetworkPolicy"}


def identity(ns, kind, name):
    return f"k8s:{ns}:{kind}:{name}"


def _probe(probe):
    safe = {
        k: probe[k]
        for k in (
            "initialDelaySeconds",
            "periodSeconds",
            "timeoutSeconds",
            "failureThreshold",
            "successThreshold",
            "tcpSocket",
            "grpc",
        )
        if k in probe
    }
    if "httpGet" in probe:
        http = probe["httpGet"]
        safe["httpGet"] = {k: http[k] for k in ("path", "port", "scheme", "host") if k in http}
        if "httpHeaders" in http:
            safe["httpGet"]["headers_required"] = True
    if "exec" in probe:
        safe["exec"] = command(probe["exec"].get("command"))
    return clean(safe)


def _container(part, c, path):
    env = []
    for i, v in enumerate(c.get("env") or []):
        item = part.environment(v["name"], v.get("value"), f"{path}.env[{i}].value")
        for k, ref in (v.get("valueFrom") or {}).items():
            if k in {"secretKeyRef", "configMapKeyRef", "fieldRef", "resourceFieldRef"}:
                item[k] = {
                    a: ref[a]
                    for a in ("name", "key", "fieldPath", "resource", "optional")
                    if a in ref
                }
        env.append(item)
    for v in c.get("envFrom") or []:
        for key in ("configMapRef", "secretRef"):
            if key in v:
                env.append({key: {"name": v[key].get("name")}, "prefix": v.get("prefix")})
    ports = [
        {
            "target": int(port["containerPort"]),
            "name": port.get("name"),
            "published": port.get("hostPort"),
            "protocol": port.get("protocol", "TCP").lower(),
        }
        for port in c.get("ports") or []
    ]
    checks = {
        key: _probe(c[key])
        for key in ("readinessProbe", "livenessProbe", "startupProbe")
        if c.get(key)
    }
    mounts = [
        {k: m.get(k) for k in ("name", "mountPath", "readOnly", "subPath")}
        for m in c.get("volumeMounts") or []
    ]
    return {
        "image": clean(c.get("image")),
        "entrypoint": command(c.get("command")),
        "command": command(c.get("args")),
        "environment": env,
        "ports": ports,
        "healthcheck": checks,
        "volumes": mounts,
        "resources": {
            k: {
                r: v
                for r, v in group.items()
                if r in {"cpu", "memory", "ephemeral-storage", "storage"}
            }
            for k, group in (c.get("resources") or {}).items()
            if k in {"requests", "limits"} and group
        },
    }


def _workload(part, spec, kind):
    template = spec.get("template") or {}
    pod = template.get("spec") or {}
    path = "spec.template.spec"
    containers = pod.get("containers") or []
    if not containers:
        part.blockers.append("Missing pod container definitions")
    for i, port in enumerate((containers[0].get("ports") or []) if containers else []):
        base = f"{path}.containers[0].ports[{i}]"
        if "protocol" not in port:
            part.sources[f"ports[{i}].protocol"] = part.source.at(base + ".protocol", "defaulted")
    extras = []
    for i, c in enumerate(containers):
        base = f"{path}.containers[{i}]"
        data = _container(part, c, base)
        if i:
            extras.append({"name": c.get("name"), **data})
            continue
        for key, value in data.items():
            original = {
                "entrypoint": "command",
                "command": "args",
                "volumes": "volumeMounts",
                "environment": "env",
            }.get(key, key)
            part.put(key, value, base if key == "healthcheck" else base + "." + original)
        for key in data["healthcheck"]:
            part.sources["healthcheck." + key] = part.source.at(base + "." + key)
        if c.get("envFrom"):
            part.sources["environment"] = part.source.at(base)
    if extras or pod.get("initContainers"):
        part.blockers.append("Review additional or init containers before recreation")
    volumes = []
    for v in pod.get("volumes") or []:
        info = {"name": v["name"]}
        for key, field in (
            ("persistentVolumeClaim", "claimName"),
            ("configMap", "name"),
            ("secret", "secretName"),
        ):
            if key in v:
                info[key] = v[key].get(field)
        if "emptyDir" in v:
            info["emptyDir"] = True
        if len(info) == 1:
            info["unsupported"] = True
            part.blockers.append("Unsupported pod volume requires a local substitute")
        volumes.append(info)
    if pod.get("imagePullSecrets"):
        part.blockers.append("Provide test registry credentials")
    part.put("restart_policy", pod.get("restartPolicy"), path + ".restartPolicy")
    if kind != "DaemonSet":
        part.put(
            "replicas",
            {"desired": spec.get("replicas")} if "replicas" in spec else None,
            "spec.replicas",
        )
    else:
        part.blockers.append("DaemonSet needs a test node placement strategy")
    part.put(
        "availability",
        clean(
            {
                k: spec[k]
                for k in ("strategy", "updateStrategy", "minReadySeconds", "podManagementPolicy")
                if k in spec
            }
        ),
        "spec",
    )
    part.put(
        "platform_specific_config",
        {
            "labels": clean((template.get("metadata") or {}).get("labels", {})),
            "container_name": containers[0].get("name") if containers else None,
            "sidecars": extras,
            "pod_volumes": volumes,
            "init_containers": [
                _container(part, c, f"{path}.initContainers[{i}]")
                for i, c in enumerate(pod.get("initContainers") or [])
            ],
            "service_name": spec.get("serviceName"),
            "claim_templates": [
                {"name": v["metadata"]["name"], **_storage(v["spec"])}
                for v in spec.get("volumeClaimTemplates") or []
            ],
        },
        "spec",
    )
    if spec.get("volumeClaimTemplates"):
        part.blockers.append("Stateful claim templates require isolated storage")


def _storage(spec):
    capacity = (spec.get("capacity") or {}).get("storage") or (
        ((spec.get("resources") or {}).get("requests") or {}).get("storage")
    )
    return dict(
        capacity=str(capacity) if capacity is not None else None,
        access_mode=spec.get("accessModes") or [],
        persistent=True,
        configuration={
            k: spec[k]
            for k in (
                "storageClassName",
                "volumeName",
                "volumeMode",
                "persistentVolumeReclaimPolicy",
            )
            if k in spec
        },
    )


def parse_kubernetes(doc, file, out):
    kind = doc["kind"]
    meta = doc.get("metadata") or {}
    name = meta.get("name")
    ns = meta.get("namespace") or "default"
    source = Source(source_file=file, resource_kind=kind, resource_name=name or "(unnamed)")
    if kind not in WORKLOADS | AUXILIARY | {
        "PersistentVolume",
        "PersistentVolumeClaim",
        "Ingress",
        "Service",
    }:
        out.unsupported.append(source)
        return
    if not name or not isinstance(ns, str):
        raise ValueError("Missing metadata")
    spec = doc.get("spec") or {}
    if not isinstance(spec, dict):
        raise ValueError("Invalid spec")
    uid = identity(ns if kind != "PersistentVolume" else "_cluster", kind, name)
    if kind in {"PersistentVolumeClaim", "PersistentVolume"}:
        out.volumes.append(
            dict(id=uid, name=name, type=kind, source_metadata=source.at("spec"), **_storage(spec))
        )
        return
    if kind in AUXILIARY:
        if kind == "ConfigMap":
            data = {"keys": sorted(set(doc.get("data") or {}) | set(doc.get("binaryData") or {}))}
        elif kind == "HorizontalPodAutoscaler":
            data = clean(
                {
                    k: spec[k]
                    for k in (
                        "scaleTargetRef",
                        "minReplicas",
                        "maxReplicas",
                        "metrics",
                        "behavior",
                        "targetCPUUtilizationPercentage",
                    )
                    if k in spec
                }
            )
        else:
            data = clean(
                {
                    k: spec[k]
                    for k in ("podSelector", "policyTypes", "ingress", "egress")
                    if k in spec
                }
            )
        out.records.append(dict(id=uid, source_metadata=source, namespace=ns, configuration=data))
        return

    part = Part(source, "kubernetes", uid, name)
    part.sources["namespace"] = source.at(
        "metadata.namespace", "explicit" if meta.get("namespace") else "defaulted"
    )
    if kind in WORKLOADS:
        _workload(part, spec, kind)
    elif kind == "Service":
        for i, port in enumerate(spec.get("ports") or []):
            for key, original in (("target", "targetPort"), ("protocol", "protocol")):
                if original not in port:
                    part.sources[f"ports[{i}].{key}"] = source.at(
                        f"spec.ports[{i}].{original}", "defaulted"
                    )
        part.put(
            "ports",
            [
                {
                    "published": p["port"],
                    "target": p.get("targetPort", p["port"]),
                    "protocol": p.get("protocol", "TCP").lower(),
                    "name": p.get("name"),
                    "node_port": p.get("nodePort"),
                }
                for p in spec.get("ports") or []
            ],
            "spec.ports",
        )
        part.put(
            "platform_specific_config",
            clean(
                {
                    k: spec[k]
                    for k in ("selector", "type", "externalName", "clusterIP", "sessionAffinity")
                    if k in spec
                }
            ),
            "spec",
        )
    else:
        routes = []

        def backend(raw, path, host=None, route=None):
            service = raw.get("service") or {}
            port = service.get("port") or {}
            if service.get("name"):
                part.link(
                    identity(ns, "Service", service["name"]),
                    "routes_to",
                    path + ".service",
                    "http",
                    port.get("number", port.get("name")),
                )
                routes.append(
                    {"host": host, "path": route, "service": service["name"], "port": port}
                )
            else:
                part.blockers.append("Unsupported ingress backend")

        if spec.get("defaultBackend"):
            backend(spec["defaultBackend"], "spec.defaultBackend")
        for i, rule in enumerate(spec.get("rules") or []):
            for j, p in enumerate((rule.get("http") or {}).get("paths") or []):
                backend(
                    p.get("backend") or {},
                    f"spec.rules[{i}].http.paths[{j}].backend",
                    rule.get("host"),
                    p.get("path"),
                )
        part.put(
            "platform_specific_config",
            clean(
                {
                    "routes": routes,
                    "class": spec.get("ingressClassName"),
                    "tls": [
                        {"secretName": v.get("secretName"), "hosts": v.get("hosts")}
                        for v in spec.get("tls") or []
                    ],
                }
            ),
            "spec",
        )
    part.values.setdefault("platform_specific_config", {})["namespace"] = ns
    out.parts.append(part)
