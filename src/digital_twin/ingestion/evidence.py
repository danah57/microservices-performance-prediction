"""Intermediate evidence and conservative projections shared by the readers."""

import re
import shlex
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from .models import Source

REDACTED = "[redacted]"
VARIABLE = re.compile(r"\$\{?([A-Za-z_][A-Za-z_0-9]*)")
SENSITIVE = re.compile(
    r"password|passwd|requirepass|token|secret|credential|authorization|api.?key|private.?key|pwd",
    re.I,
)


def references(value):
    return sorted(set(VARIABLE.findall(str(value))))


def clean(value):
    """Remove interpolation defaults. Never use on raw env, data or secret blocks."""
    if isinstance(value, dict):
        return {
            str(k): REDACTED
            if SENSITIVE.search(str(k)) and k not in {"secretName", "secrets"}
            else clean(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, str):
        if ("@" in value and ":" in value.split("@")[0]) or "?" in value:
            return REDACTED
        if "$" in value:
            return " ".join("$" + "{" + v + "}" for v in references(value)) or REDACTED
    return value


def command(value):
    if value is None:
        return None
    parts = shlex.split(value) if isinstance(value, str) else value
    if not isinstance(parts, list):
        raise ValueError("Invalid command")
    safe = []
    for i, item in enumerate(parts):
        token = str(item)
        previous = str(parts[i - 1]) if i else ""
        if (
            SENSITIVE.search(token)
            or SENSITIVE.search(previous)
            or previous in {"-p", "-e", "-c", "-u", "-H", "--env"}
            or "://" in token
            or "=" in token
            or " " in token
        ):
            safe.append(REDACTED)
        else:
            safe.append(clean(token))
    if isinstance(value, str):
        return value if safe == parts else REDACTED
    return safe


def env_entry(name, value=None):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][\w.-]*", name):
        raise ValueError("Invalid environment variable name")
    return {"name": name, "references": references(value)}


@dataclass
class Part:
    source: Source
    platform: str
    id: str
    name: str
    values: dict = field(default_factory=dict)
    sources: dict = field(default_factory=dict)
    # Targets are unresolved until all input files and namespaces have been indexed.
    links: list = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)

    def put(self, key, value, path, method="explicit"):
        if value is not None and value != [] and value != {}:
            self.values[key] = value
            self.sources[key] = self.source.at(path, method)

    def link(self, target, relation, path, protocol=None, port=None, method="explicit"):
        self.links.append((target, relation, self.source.at(path, method), protocol, port))

    def environment(self, name, value, path):
        item = env_entry(name, value)
        item["property_path"] = path.removesuffix(".value")
        if (
            isinstance(value, str)
            and "$" not in value
            and not SENSITIVE.search(name)
            and re.search(
                r"(?:^|_)(URL|URI|HOST|HOSTNAME|SERVER|ENDPOINT|ADDR|ADDRESS)$", name, re.I
            )
        ):
            try:
                endpoint = urlsplit(value if "://" in value else "//" + value)
                port = endpoint.port
            except ValueError:
                self.blockers.append("Invalid endpoint at " + path)
                return item
            if endpoint.hostname:
                self.link(
                    endpoint.hostname,
                    "connects_to",
                    path,
                    endpoint.scheme or None,
                    port,
                    "inferred",
                )
        return item


@dataclass
class Evidence:
    parts: list[Part] = field(default_factory=list)
    records: list = field(default_factory=list)
    networks: list = field(default_factory=list)
    volumes: list = field(default_factory=list)
    builds: dict = field(default_factory=dict)
    env_files: list = field(default_factory=list)
    unsupported: list[Source] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    profiles: list = field(default_factory=list)
