"""Read Dockerfile metadata without building images or running instructions."""

import re
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from pathlib import Path

from digital_twin.contracts import InfrastructureComponent
from digital_twin.ingestion.kubernetes import DATABASE_IMAGES


class DockerfileComponent(InfrastructureComponent):
    """Extra build metadata stays out of the simulation contract."""

    stage: str | None
    exposed_ports: list[str]
    startup_instructions: list[str]


@dataclass
class _Stage:
    image: str
    name: str | None = None
    ports: list[str] = field(default_factory=list)
    startup: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _instructions(source: str) -> Iterator[tuple[str, str]]:
    pending = ""
    for line in source.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            if re.fullmatch(r"#\s*escape\s*=\s*`", line, re.I):
                raise ValueError("Backtick continuation is unsupported")
            continue
        if line.endswith("\\"):
            pending += line[:-1]
            continue
        parts = (pending + line).split(maxsplit=1)
        pending = ""
        if len(parts) != 2:
            raise ValueError("Expected a Dockerfile instruction with arguments")
        op, value = parts
        if "<<" in value and op.upper() in {"RUN", "COPY", "ADD"}:
            raise ValueError("Dockerfile heredocs are unsupported")
        yield op.upper(), value
    if pending:
        raise ValueError("Unfinished Dockerfile continuation")


def load_dockerfile(
    path: str | Path, *, name: str | None = None, target: str | None = None
) -> list[DockerfileComponent]:
    """Select one build target (last by default), following local FROM aliases."""
    stages: dict[str, _Stage] = {}
    stage = None
    for op, value in _instructions(Path(path).read_text(encoding="utf-8-sig")):
        if op == "FROM":
            match = re.fullmatch(r"(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+([\w.-]+))?", value, re.I)
            if not match or match[1].startswith("-"):
                raise ValueError("Expected FROM [--platform=...] IMAGE [AS NAME]")
            image, alias = match.groups()
            parent = stages.get(image.lower())
            if parent:
                stage = replace(
                    parent, name=alias, ports=parent.ports.copy(),
                    startup=parent.startup.copy(), notes=parent.notes.copy(),
                )
            else:
                stage = _Stage(image, alias)
            if alias:
                if alias.lower() in stages:
                    raise ValueError(f"Duplicate Dockerfile stage: {alias}")
                stages[alias.lower()] = stage
        elif stage is None:
            if op != "ARG":
                raise ValueError("Expected FROM before Dockerfile instructions")
        elif op == "EXPOSE":
            for item in value.lower().split():
                port, _, protocol = item.partition("/")
                if "$" in item:
                    stage.notes.append("Skipped variable-based EXPOSE; supply ports separately")
                    continue
                if not re.fullmatch("[0-9]{1,5}", port) or not 1 <= int(port) <= 65535:
                    raise ValueError("Expected a literal EXPOSE port from 1 to 65535")
                if protocol not in {"", "tcp", "udp", "sctp"}:
                    raise ValueError("Unsupported EXPOSE protocol")
                endpoint = f"{int(port)}/{protocol or 'tcp'}"
                if endpoint not in stage.ports:
                    stage.ports.append(endpoint)
        elif op in {"CMD", "ENTRYPOINT"} and op not in stage.startup:
            stage.startup.append(op)

    if stage is None:
        raise ValueError("No FROM instruction found in Dockerfile")
    if target is not None:
        if target.lower() not in stages:
            raise ValueError(f"Unknown target {target!r}. Named stages: {', '.join(stages)}")
        stage = stages[target.lower()]

    image_name = stage.image.split("@")[0].split("/")[-1].split(":")[0]
    if "$" in stage.image:
        stage.notes.append("Base image contains unresolved build variables")
    stage.notes.extend([
        "Image is the FROM base. Only explicit Dockerfile instructions were inspected.",
        "Replica count defaults to 1. CPU and memory use twin defaults.",
        "Service dependencies are unknown. Build stages are not runtime services.",
    ])
    return [DockerfileComponent(
        name=name or stage.name or "app",
        kind="database" if image_name in DATABASE_IMAGES else "application",
        images=[stage.image],
        stage=stage.name,
        exposed_ports=stage.ports,
        startup_instructions=stage.startup,
        notes=stage.notes,
    )]
