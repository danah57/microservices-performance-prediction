import pytest
from pydantic import ValidationError

from digital_twin.contracts import InfrastructureComponent, Topology
from digital_twin.twin.topology import build_topology, edges_without_calls, load_call_map

COMPONENTS = [
    InfrastructureComponent(
        name="api",
        depends_on=["db", "mail"],
        dependency_evidence={"db": "environment variable DB_HOST"},
    ),
    InfrastructureComponent(name="db", kind="database"),
    InfrastructureComponent(name="mail"),
]


@pytest.fixture
def topology() -> Topology:
    return build_topology("demo", COMPONENTS)


def _write(tmp_path, source: str, target: str, extra: str = ""):
    path = tmp_path / "calls.yaml"
    path.write_text(
        f"calls: [{{source: {source}, source_operation: GET /, target: {target}, "
        f"operation: POST /send, protocol: http, mode: asynchronous, calls_per_request: null, "
        f"evidence: api.py{extra}}}]",
        encoding="utf-8",
    )
    return path


def test_topology_keeps_services_and_evidence(topology) -> None:
    assert topology.nodes == ["api", "db", "mail"]
    assert [(edge.source, edge.target, edge.evidence) for edge in topology.edges] == [
        ("api", "db", "environment variable DB_HOST"),
        ("api", "mail", "listed in depends_on"),
    ]


def test_dependency_on_a_missing_service_is_rejected() -> None:
    with pytest.raises(ValidationError, match="unknown nodes"):
        build_topology("demo", COMPONENTS[:1])


def test_edges_without_described_calls_are_reported(topology, tmp_path) -> None:
    call_map = load_call_map(_write(tmp_path, "api", "mail"), topology)
    [call] = call_map.calls_from("api", "GET /")
    assert (call.mode, call.calls_per_request) == ("asynchronous", None)
    assert call_map.calls_from("api", "GET /other") == []
    assert [edge.target for edge in edges_without_calls(topology, call_map)] == ["db"]


@pytest.mark.parametrize(("source", "target"), [("mail", "api"), ("api", "typo")])
def test_calls_without_a_dependency_are_rejected(topology, tmp_path, source, target) -> None:
    with pytest.raises(ValueError, match=f"{source} -> {target}"):
        load_call_map(_write(tmp_path, source, target), topology)


def test_unknown_fields_and_empty_files_are_rejected(topology, tmp_path) -> None:
    with pytest.raises(ValidationError, match="retries"):
        load_call_map(_write(tmp_path, "api", "db", ", retries: 3"), topology)
    empty = tmp_path / "empty.yaml"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="YAML mapping"):
        load_call_map(empty, topology)
