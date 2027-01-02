"""Build-only evidence. No stage is a deployed service."""

import json
import re
import shlex
from copy import deepcopy

from .dockerfile import _instructions
from .evidence import clean, command, references
from .models import Source


def parse_dockerfile(text, file, out):
    stages = []
    aliases = {}
    global_args = []
    stage = None
    for index, (op, value) in enumerate(_instructions(text)):
        path = f"instructions[{index}].{op}"
        if op == "FROM":
            match = re.fullmatch(r"(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+([\w.-]+))?", value, re.I)
            if not match or match[1].startswith("-"):
                raise ValueError("Invalid FROM")
            image, alias = match.groups()
            stage = deepcopy(aliases.get(image.lower())) or dict(
                base_image=clean(image),
                exposed_ports=[],
                command=None,
                entrypoint=None,
                arguments=global_args.copy(),
                environment=[],
                property_sources={"base_image": path},
            )
            stage.update(
                stage=alias,
                parent=image if image.lower() in aliases else None,
                source_metadata=Source(
                    source_file=file,
                    resource_kind="Dockerfile",
                    resource_name=alias or str(len(stages)),
                    property_path=path,
                ),
            )
            if alias:
                if alias.lower() in aliases:
                    raise ValueError("Duplicate stage")
                aliases[alias.lower()] = stage
            stages.append(stage)
        elif op == "ARG":
            key = value.partition("=")[0].strip()
            if not re.fullmatch(r"[A-Za-z_]\w*", key):
                raise ValueError("Invalid ARG")
            (global_args if stage is None else stage["arguments"]).append(
                {"name": key, "property_path": path}
            )
        elif stage is None:
            raise ValueError("No FROM")
        elif op == "EXPOSE":
            for port in value.split():
                if "$" in port:
                    out.warnings.append(f"{file}: variable-based EXPOSE unresolved")
                    continue
                number, _, proto = port.partition("/")
                if not 1 <= int(number) <= 65535 or proto.lower() not in {"", "udp", "tcp", "sctp"}:
                    raise ValueError("Invalid EXPOSE")
                stage["exposed_ports"].append(
                    dict(target=int(number), protocol=proto.lower() or "tcp", property_path=path)
                )
        elif op in ("CMD", "ENTRYPOINT", "USER", "WORKDIR"):
            key = "command" if op == "CMD" else op.lower()
            if op in {"CMD", "ENTRYPOINT"}:
                args = json.loads(value) if value.startswith("[") else value
                stage[key] = command(args)
            else:
                stage[key] = clean(value)
            stage["property_sources"][key] = path
        elif op == "ENV":
            words = shlex.split(value)
            for pair in words if "=" in words[0] else words[:1]:
                name, _, val = pair.partition("=")
                if not re.fullmatch(r"[A-Za-z_]\w*", name):
                    raise ValueError("Invalid ENV")
                stage["environment"].append(
                    dict(name=name, references=references(val), property_path=path)
                )
        elif op not in {
            "COPY",
            "ADD",
            "RUN",
            "VOLUME",
            "HEALTHCHECK",
            "STOPSIGNAL",
            "SHELL",
            "ONBUILD",
            "LABEL",
            "MAINTAINER",
        }:
            out.warnings.append(f"{file}: unsupported Dockerfile instruction at {index}")
    if not stages:
        raise ValueError("Missing FROM")
    out.builds[file] = stages
