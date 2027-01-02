"""Describe which services depend on each other, and which calls each request makes.

`Topology` comes from configuration files: it proves that a service is set up to reach another.
Configuration does not say which endpoint is called or how often, so a `CallMap` is loaded from
an explicit file and checked against the topology.
"""

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import Field

from digital_twin.contracts import InfrastructureComponent, StrictModel, Topology, TopologyEdge


class ServiceCall(StrictModel):
    """One call that a service makes while handling a request."""

    source: str = Field(min_length=1)
    source_operation: str = Field(min_length=1, description="Request being handled by the source")
    target: str = Field(min_length=1)
    operation: str = Field(min_length=1, description="Endpoint or database operation called")
    protocol: Literal["http", "sql"]
    mode: Literal["synchronous", "asynchronous"] = Field(
        description="Synchronous means the source request waits for the reply, even if the code "
        "uses async/await; asynchronous means it continues without waiting"
    )
    calls_per_request: int | None = Field(
        ge=1, description="Calls made by one successful source request; None means not known"
    )
    evidence: str = Field(min_length=1, description="Source file that makes the call")


class CallMap(StrictModel):
    """Calls in the order they run. Calls from one request never overlap."""

    schema_version: Literal[1] = 1
    calls: list[ServiceCall] = Field(default_factory=list)

    def calls_from(self, service: str, operation: str) -> list[ServiceCall]:
        """Return the calls one request makes, in order. Empty means that none are listed."""
        return [
            call
            for call in self.calls
            if call.source == service and call.source_operation == operation
        ]


def build_topology(system_name: str, components: list[InfrastructureComponent]) -> Topology:
    """Turn parsed components into a graph, keeping the setting that revealed each edge."""
    return Topology(
        system_name=system_name,
        nodes=[component.name for component in components],
        edges=[
            TopologyEdge(
                source=component.name,
                target=target,
                evidence=component.dependency_evidence.get(target, "listed in depends_on"),
            )
            for component in components
            for target in component.depends_on
        ],
    )


def load_call_map(path: str | Path, topology: Topology) -> CallMap:
    """Load a call file, rejecting calls between services the topology does not connect."""
    with Path(path).open("r", encoding="utf-8") as handle:
        raw: Any = yaml.safe_load(handle)
    if not isinstance(raw, dict):
        raise ValueError(f"Expected a YAML mapping at the root of {path}")
    call_map = CallMap.model_validate(raw)
    unknown = {(call.source, call.target) for call in call_map.calls} - _pairs(topology)
    if unknown:
        listed = ", ".join(f"{source} -> {target}" for source, target in sorted(unknown))
        raise ValueError(f"Calls in {path} have no matching dependency in the topology: {listed}")
    return call_map


def edges_without_calls(topology: Topology, call_map: CallMap) -> list[TopologyEdge]:
    """Return configured dependencies whose calls nobody has described yet."""
    described = {(call.source, call.target) for call in call_map.calls}
    return [edge for edge in topology.edges if (edge.source, edge.target) not in described]


def _pairs(topology: Topology) -> set[tuple[str, str]]:
    return {(edge.source, edge.target) for edge in topology.edges}
