"""Readiness concerns reproducibility and topology, not live verification."""

from graphlib import CycleError, TopologicalSorter

from .evidence import REDACTED


def validate(model, out, parts):
    report = model.validation
    builder = report.builder_readiness
    topology = report.digital_twin_readiness
    if not model.components:
        out.errors.append("Supply Kubernetes or Compose. A Dockerfile alone is build metadata.")
    report.unsupported_resources = out.unsupported
    for ref in out.unsupported:
        out.blockers.append(f"{ref.source_file}: unsupported {ref.resource_kind}")
    for network in model.networks:
        if network.configuration.get("external"):
            out.blockers.append(f"{network.id}: external network needs a test substitute")
    for vol in model.volumes:
        if vol.persistent and not vol.mount_paths:
            out.blockers.append(f"{vol.id}: review isolated storage and volume binding")
    profiles = set()
    for profile in model.performance_profiles:
        if profile.component_id not in parts or profile.component_id in profiles:
            out.errors.append(
                "Duplicate or unknown performance profile component: " + profile.component_id
            )
        profiles.add(profile.component_id)
    if not model.workload_profile:
        out.warnings.append("No workload profile supplied")
    startup = TopologicalSorter()
    for edge in model.connections:
        if edge.relationship == "depends_on":
            startup.add(edge.source, edge.target)
    try:
        startup.prepare()
    except CycleError as error:
        for uid in error.args[1]:
            parts[uid].blockers.append("Cyclic startup dependencies")
    blocked = set()
    for c in model.components:
        part = parts[c.id]
        kind = c.source_metadata.resource_kind
        route = kind in {"Service", "Ingress"}
        config = c.platform_specific_config
        if not route:
            if not c.image and not c.build:
                part.blockers.append("Missing image or build context")
            if c.resources["limits"].cpu_millicores is None:
                out.warnings.append(f"{c.id}: CPU limit unknown")
            if c.resources["limits"].memory_bytes is None:
                out.warnings.append(f"{c.id}: memory limit unknown")
            if c.id not in profiles:
                out.warnings.append(f"{c.id}: performance profile missing")
            if not c.command and not c.entrypoint:
                part.blockers.append("Verify image startup defaults or provide a startup command")
            if c.environment or any(
                config.get(k) for k in ("env_file", "secrets", "configs", "tls")
            ):
                part.blockers.append(
                    "Provide test environment values and verify secret/config references"
                )
            if not part.links:
                out.warnings.append(
                    f"{c.id}: no dependencies identified; confirm whether standalone"
                )
        if c.healthcheck and any(
            isinstance(probe, dict) and probe.get("httpGet", {}).get("headers_required")
            for probe in c.healthcheck.values()
        ):
            part.blockers.append("Configure probe headers for testing")
        if kind == "Ingress":
            if not config.get("routes") or config.get("tls"):
                part.blockers.append("Confirm ingress backends and test TLS references")
        elif not c.ports:
            part.blockers.append("No ports declared; confirm connectivity or worker-only role")
        for p in c.ports:
            for field in ("published", "target"):
                port = p.get(field)
                if port is None and field == "target":
                    out.errors.append(f"{c.id}: missing target port")
                if isinstance(port, int) and not 1 <= port <= 65535:
                    out.errors.append(f"{c.id}: invalid {field} port")
        if (
            c.replicas.minimum is not None
            and c.replicas.maximum is not None
            and c.replicas.minimum > c.replicas.maximum
        ):
            out.errors.append(f"{c.id}: invalid scaling range")
        if c.type == "other":
            out.warnings.append(f"{c.id}: type uncertain")
        if REDACTED in c.model_dump_json() or "${" in c.model_dump_json():
            part.blockers.append(
                "Supply redacted settings or resolve variables in the isolated environment"
            )
        if part.blockers:
            blocked.add(c.id)
            out.blockers.extend(f"{c.id}: {issue}" for issue in part.blockers)
        builder.components[c.id] = (
            "requires_substitute"
            if any("substitute" in s for s in part.blockers)
            else "needs_input"
            if part.blockers
            else "defined"
        )
        topology.components[c.id] = "identified"
    # Propagate blocked dependencies to callers without depending on input order.
    while True:
        pending = {e.source for e in model.connections if e.target in blocked} - blocked
        if not pending:
            break
        for uid in sorted(pending):
            builder.components[uid] = "needs_input"
            out.blockers.append(uid + ": a dependency requires review")
        blocked.update(pending)
    report.errors = list(dict.fromkeys(out.errors))
    report.warnings = list(dict.fromkeys(out.warnings + out.blockers))
    report.status = "invalid" if report.errors else "needs_review" if report.warnings else "valid"
    topology.blockers = report.errors.copy()
    topology.ready = bool(model.components) and not topology.blockers
    builder.blockers = list(dict.fromkeys(report.errors + out.blockers))
    builder.ready = bool(model.components) and not builder.blockers
    if profiles and not report.errors:
        report.calibration = "profiles_supplied"
