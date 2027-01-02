"""Read static Compose definitions, without interpolation or file expansion."""

from .evidence import Part, clean, command, references
from .models import Source


def _source(file, kind, name, path):
    return Source(source_file=file, resource_kind=kind, resource_name=name, property_path=path)


def _port(port):
    if isinstance(port, dict):
        return clean(
            {
                k: port[k]
                for k in ("host_ip", "target", "published", "protocol", "mode", "name")
                if k in port
            }
        )
    if "$" in str(port):
        import re

        port = re.sub(r"\$\{([A-Za-z_]\w*)[^}]*\}", r"$\1", str(port))
    address, _, proto = str(port).partition("/")
    parts = address.rsplit(":", 2)

    def number(x):
        if x.isdecimal():
            return int(x)
        if "$" in x:
            return clean(x)
        raise ValueError("Invalid port")

    return dict(
        target=number(parts[-1]),
        protocol=proto or "tcp",
        published=number(parts[-2]) if len(parts) > 1 and parts[-2] else None,
        host_ip=parts[0] if len(parts) > 2 else None,
    )


def _mount(m):
    if isinstance(m, dict):
        return clean(
            {k: m[k] for k in ("source", "target", "type", "read_only", "consistency") if k in m}
        )
    fields = m.split(":")
    if len(fields) == 1:
        return {"target": m, "type": "volume", "source": None}
    src, dest, *options = fields
    return clean(
        {
            "source": src,
            "target": dest,
            "type": "bind" if src.startswith((".", "/", "~", "$")) else "volume",
            "read_only": bool(options and "ro" in options[0].split(",")),
        }
    )


def _service(part, s):
    root = "services." + part.name + "."

    def put(key, value, origin=None):
        part.put(key, value, root + (origin or key))

    put("image", clean(s.get("image")))
    build = s.get("build")
    if build is not None:
        if isinstance(build, str):
            build = {"context": build}
        info = clean(
            {k: build[k] for k in ("context", "dockerfile", "target", "platforms") if k in build}
        )
        args = build.get("args") or []
        info["argument_names"] = [v.split("=", 1)[0] for v in args]
        if "dockerfile_inline" in build:
            part.blockers.append("Inline Dockerfiles are unsupported")
        for key, default in (("context", "."), ("dockerfile", "Dockerfile")):
            if key not in info:
                info[key] = default
                part.sources["build." + key] = part.source.at(root + "build", "defaulted")
        put("build", info)

    deploy = s.get("deploy") or {}
    replicas = deploy.get("replicas", s.get("scale"))
    if references(replicas):
        part.blockers.append("Resolve replica count from supplied variables")
    elif replicas is not None:
        put(
            "replicas",
            {"desired": deploy.get("replicas", s.get("scale"))},
            "deploy.replicas" if "replicas" in deploy else "scale",
        )
    resources = deploy.get("resources") or {}
    for group, source, keys in (
        ("limits", "limits", ("cpus", "mem_limit")),
        ("requests", "reservations", ("cpu_reservation", "mem_reservation")),
    ):
        for key, short in zip(("cpus", "memory"), keys, strict=True):
            values = resources.get(source) or {}
            value = values.get(key, s.get(short))
            if value is not None:
                part.values.setdefault("resources", {}).setdefault(group, {})[key] = value
                path = "deploy.resources." + source + "." + key if key in values else short
                part.sources["resources." + group + "." + key] = part.source.at(root + path)

    ports = [_port(p) for p in s.get("ports") or []]
    for i, p in enumerate(s.get("expose") or []):
        part.sources[f"ports[{len(ports)}]"] = part.source.at(root + f"expose[{i}]")
        ports.append(_port(p))
    put("ports", ports, "ports" if s.get("ports") else "expose")
    environment = s.get("environment") or {}
    if isinstance(environment, list):
        env = [
            part.environment(v.partition("=")[0], v.partition("=")[2], root + f"environment[{i}]")
            for i, v in enumerate(environment)
        ]
    else:
        env = [part.environment(k, v, root + "environment." + k) for k, v in environment.items()]
    put("environment", env)
    put("volumes", [_mount(m) for m in s.get("volumes") or []])
    if not s.get("network_mode"):
        part.put(
            "networks",
            ["compose:" + n for n in (s.get("networks") or ["default"])],
            root + "networks",
            "explicit" if s.get("networks") else "defaulted",
        )
    for k in ("command", "entrypoint"):
        if s.get(k) in ([], ""):
            part.values[k] = []
            part.sources[k] = part.source.at(root + k)
        else:
            put(k, command(s.get(k)))
    if s.get("healthcheck"):
        check = s["healthcheck"]
        safe = {
            k: check[k]
            for k in ("interval", "retries", "timeout", "start_period", "start_interval", "disable")
            if k in check
        }
        if "test" in check:
            safe["test"] = command(check["test"])
        put("healthcheck", clean(safe))
    restart = deploy.get("restart_policy") or {}
    put(
        "restart_policy",
        str(s["restart"]) if "restart" in s else restart.get("condition"),
        "restart" if "restart" in s else "deploy.restart_policy.condition",
    )
    put(
        "availability",
        clean(
            {
                k: deploy[k]
                for k in ("restart_policy", "update_config", "rollback_config", "mode", "placement")
                if k in deploy
            }
        ),
        "deploy",
    )
    deps = s.get("depends_on") or []
    if not isinstance(deps, (dict, list)):
        raise ValueError("Invalid dependencies")
    for n in deps:
        part.link(
            "compose:" + n,
            "depends_on",
            root + "depends_on" + ("." + n if isinstance(deps, dict) else f"[{deps.index(n)}]"),
        )
    for i, link in enumerate(s.get("links") or []):
        part.link("compose:" + link.split(":")[0], "connects_to", root + f"links[{i}]")
    config = {
        k: s[k]
        for k in (
            "env_file",
            "network_mode",
            "profiles",
            "secrets",
            "configs",
            "container_name",
            "working_dir",
            "user",
            "platform",
            "depends_on",
        )
        if k in s
    }
    if isinstance(s.get("networks"), dict):
        config["networks"] = {
            k: {a: v[a] for a in ("aliases", "ipv4_address", "ipv6_address") if a in (v or {})}
            for k, v in s["networks"].items()
        }
    if s.get("secrets"):
        config["secrets"] = [
            v if isinstance(v, str) else {k: v[k] for k in ("source", "target") if k in v}
            for v in s["secrets"]
        ]
    part.put("platform_specific_config", clean(config), part.source.property_path)
    if "extends" in s or "volumes_from" in s or "network_mode" in s:
        part.blockers.append("Review inherited definitions or nonstandard networking")


def parse_compose(doc, file, out):
    for key in ("secrets", "configs"):
        for name, definition in (doc.get(key) or {}).items():
            # Keep only source references. Never follow file paths or copy inline content.
            cfg = definition or {}
            out.records.append(
                dict(
                    id=f"compose:{key}:{name}",
                    source_metadata=_source(file, "Compose" + key.title(), name, key + "." + name),
                    configuration=clean(
                        {k: cfg[k] for k in ("name", "file", "external", "environment") if k in cfg}
                    ),
                )
            )
    if "include" in doc:
        out.blockers.append("Compose include requires explicit, isolated inputs")
    for key in ("networks", "volumes"):
        for name, raw in (doc.get(key) or {}).items():
            cfg = raw or {}
            ref = _source(file, "Compose" + key[:-1].title(), name, key + "." + name)
            item = dict(
                id="compose:" + name,
                name=name,
                source_metadata=ref,
                configuration=clean(
                    {
                        k: cfg[k]
                        for k in (
                            "driver",
                            "external",
                            "name",
                            "internal",
                            "attachable",
                            "enable_ipv6",
                            "ipam",
                        )
                        if k in cfg
                    }
                ),
            )
            if key == "networks":
                out.networks.append(dict(**item, driver=cfg.get("driver")))
            else:
                out.volumes.append(dict(**item, type="volume", persistent=True))
    for name, service in doc["services"].items():
        ref = _source(file, "ComposeService", name, "services." + name)
        part = Part(ref, "docker_compose", "compose:" + name, name)
        if not isinstance(service, dict):
            out.errors.append(f"{file}: expected a service mapping for {name}")
            continue
        for k in ("ports", "expose", "volumes", "links", "profiles"):
            if k in service and not isinstance(service[k], list):
                raise ValueError("Expected list")
        for k in ("networks", "environment"):
            if k in service and not isinstance(service[k], (list, dict)):
                raise ValueError("Expected list or mapping")
        ignored = set(service) - set(
            (
                "image build command entrypoint ports expose environment env_file volumes "
                "networks network_mode profiles secrets configs container_name "
                "working_dir user platform "
                "depends_on links deploy restart scale cpus mem_limit cpu_reservation "
                "mem_reservation healthcheck"
            ).split()
        )
        if ignored:
            part.blockers.append("Unsupported Compose options: " + ", ".join(sorted(ignored)))
        _service(part, service)
        out.parts.append(part)
