import json
from pathlib import Path

import pytest

from digital_twin.ingestion.models import Infrastructure
from digital_twin.ingestion.parser_service import parse_infrastructure

EXAMPLE = Path(__file__).resolve().parents[2] / "examples/infrastructure/input"


def parse(tmp_path, files):
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(content, encoding="utf-8")
    return parse_infrastructure(tmp_path)


def test_combined_sample_and_provenance():
    model = parse_infrastructure(EXAMPLE, name="example")
    assert model.validation.status == "needs_review", model.validation.errors
    assert model.validation.digital_twin_readiness.ready
    assert not model.validation.builder_readiness.ready
    assert model.performance_profiles == []
    assert model.validation.calibration == "uncalibrated"
    assert model.workload_profile.expected_rps == 20
    assert len(model.volumes) == 3
    assert {
        r["source_metadata"].resource_kind
        for r in model.deployment_metadata["kubernetes_resources"]
    } == {"ConfigMap", "NetworkPolicy", "HorizontalPodAutoscaler"}
    nodes = {c.id: c for c in model.components}
    api = nodes["k8s:default:Deployment:api"]
    assert api.replicas.model_dump() == dict(desired=2, minimum=2, maximum=6)
    assert api.property_sources["replicas.desired"].property_path == "spec.replicas"
    assert api.property_sources["replicas.maximum"].resource_kind == "HorizontalPodAutoscaler"
    assert api.resources["requests"].cpu_millicores == 250
    assert api.resources["limits"].memory_bytes == 512 * 2**20
    assert api.healthcheck["readinessProbe"]["httpGet"]["path"] == "/ready"
    assert api.environment[1]["secretKeyRef"]["name"] == "test-db"
    assert any("/var/lib/postgresql/data" in v.mount_paths for v in model.volumes)
    assert any(
        e.source.endswith(":Ingress:public") and e.target.endswith(":Service:api") and e.port == 80
        for e in model.connections
    )
    assert any(
        e.source == api.id and e.target.endswith(":Service:db") and e.discovery_method == "inferred"
        for e in model.connections
    )
    assert any(
        e.target.endswith(":StatefulSet:postgres") and e.relationship == "routes_to"
        for e in model.connections
    )
    worker = nodes["compose:worker"]
    assert worker.command == ["worker.py"]
    assert worker.entrypoint == ["python"]
    assert worker.build["base_image"] == "python:3.12-slim"
    assert worker.property_sources["command"].source_file == "Dockerfile"
    assert worker.resources["limits"].cpu_millicores == 500
    assert worker.ports[0]["host_ip"] == "127.0.0.1"
    assert model.networks[0].driver == "bridge"
    assert worker.id in model.networks[0].members
    assert nodes["compose:cache"].healthcheck["interval"] == "5s"
    assert Infrastructure.model_validate_json(model.model_dump_json()).schema_version == "1.0"


def test_dockerfile_is_not_a_service(tmp_path):
    m = parse(
        tmp_path, {"Dockerfile": 'FROM python AS base\nEXPOSE 80/udp\nFROM base\nCMD ["app"]'}
    )
    assert not m.components
    assert m.validation.status == "invalid"
    stage = m.deployment_metadata["dockerfiles"]["Dockerfile"][-1]
    assert stage["exposed_ports"][0]["protocol"] == "udp"
    assert stage["command"] == ["app"]


def test_compose_precedence_and_namespaces(tmp_path):
    k = "kind: Deployment\nmetadata: {name: api, namespace: %s}\nspec: {}\n"
    m = parse(
        tmp_path,
        {
            "app.yaml": k % "east" + "---\n" + k % "west",
            "compose.yaml": "services: {api: {image: api:3}}",
        },
    )
    assert len(m.components) == 2
    assert len({c.id for c in m.components}) == 2
    assert any("precedence" in s for s in m.validation.warnings)
    assert all(c.image is None for c in m.components)
    assert (
        m.components[0].property_sources["resources.limits.memory_bytes"].discovery_method
        == "unknown"
    )


def test_secrets_are_omitted(tmp_path):
    m = parse(
        tmp_path,
        {
            "compose.yml": """
services:
  api:
    build:
      context: .
      args: {TOKEN: neverprint}
    environment:
      DATABASE_URL: postgres://name:neverprint@db:5432/app
      PASSWORD: ${CREDENTIAL:-neverprint}
    command: ["server","--token","neverprint"]
  db: {image: postgres}
""",
            ".env": "PASSWORD=neverprint\nKEY=$SECRET_REF",
            "Dockerfile": "FROM python\n"
            "ENV SECRET=neverprint\nARG TOKEN=neverprint\nRUN echo neverprint",
            "data.yaml": "kind: ConfigMap\nmetadata: {name: info}\n"
            "data: {password: neverprint}\n---\nkind: Secret\n"
            "metadata: {name: key}\ndata: {KEY: neverprint}",
        },
    )
    text = m.model_dump_json()
    assert not m.validation.errors
    assert "neverprint" not in text
    assert "SECRET_REF" in text and "CREDENTIAL" in text
    assert m.connections[0].target == "compose:db"
    assert m.validation.unsupported_resources[0].resource_kind == "Secret"


def test_readiness_and_profiles(tmp_path):
    m = parse(
        tmp_path,
        {
            "app.yaml": """
services:
  api:
    image: company/app
    command: ["serve"]
    ports: ["8080:80"]
    cpus: 1
    mem_limit: 256m
  standalone:
    image: nginx
    ports: ["80"]
    command: ["nginx"]
""",
            "bench.json": json.dumps(
                {
                    "performance_profiles": [
                        {"source": "benchmark", "component_id": "compose:api", "p95_latency_ms": 80}
                    ]
                }
            ),
        },
    )
    assert m.validation.builder_readiness.ready
    assert m.validation.digital_twin_readiness.ready
    assert not m.connections
    assert m.performance_profiles[0].p95_latency_ms == 80
    assert m.performance_profiles[0].capacity_rps is None
    assert m.workload_profile is None
    assert m.components[0].property_sources["networks"].discovery_method == "defaulted"


def test_nested_build_and_explicit_dependencies(tmp_path):
    m = parse(
        tmp_path,
        {
            "compose.yaml": "services:\n  a: {build: ./src, depends_on: [b]}\n  b: {image: redis}",
            "src/Dockerfile": 'FROM python\nEXPOSE 8000\nCMD ["serve"]',
        },
    )
    assert m.components[0].build["resolved_dockerfile"] == "src/Dockerfile"
    assert m.connections[0].discovery_method == "explicit"
    assert m.connections[0].target == "compose:b"


@pytest.mark.parametrize(
    "content",
    [
        "services: [",
        "services: {web: []}",
        "services: {web: {ports: [99999]}}",
        "kind: Deployment\nspec: {}",
        "services:\n  api: {}\n  api: {}",
        "services: &a [*a]",
    ],
)
def test_invalid_documents(tmp_path, content):
    assert parse(tmp_path, {"app.yaml": content}).validation.status == "invalid"


def test_duplicate_across_files(tmp_path):
    doc = "services: {a: {image: nginx}}"
    m = parse(tmp_path, {"first.yaml": doc, "second.yaml": doc})
    assert m.validation.status == "invalid"
    assert len(m.components) == 1


def test_empty_missing_and_unknown(tmp_path):
    for inputs in ([], tmp_path, tmp_path / "missing.yaml"):
        assert parse_infrastructure(inputs).validation.status == "invalid"
    m = parse(
        tmp_path,
        {
            "data.yaml": "kind: List\nitems:\n- {kind: Job, metadata: {name: x}}\n"
            "- {kind: Deployment, metadata: {name: a}}",
            "app.tf": "invalid",
        },
    )
    assert len(m.validation.unsupported_resources) == 2
    assert m.validation.digital_twin_readiness.ready
    assert not m.validation.builder_readiness.ready
    assert m.components[0].type == "other"
    assert m.components[0].replicas.desired is None


def test_requests_only_and_defaults(tmp_path):
    m = parse(
        tmp_path,
        {
            "config.yml": """
services:
  api:
    image: api
    deploy:
      resources:
        reservations: {cpus: "0.125"}
    ports: [{target: 80}]
    secrets: [db_key]
secrets:
  db_key: {file: ./credentials}
"""
        },
    )
    c = m.components[0]
    assert c.resources["requests"].cpu_millicores == 125
    assert c.resources["limits"].cpu_millicores is None
    assert c.property_sources["ports[0].protocol"].discovery_method == "defaulted"
    assert c.platform_specific_config["secrets"] == ["db_key"]
    assert (
        m.deployment_metadata["compose_references"][0]["configuration"]["file"] == "./credentials"
    )
    assert m.validation.digital_twin_readiness.ready
    assert not m.validation.builder_readiness.ready


def test_reference_defaults_and_cycle(tmp_path):
    m = parse(
        tmp_path,
        {
            "compose.yaml": """
services:
  api:
    image: "${IMAGE:-hidden}"
    ports: ["${PORT:-1234}:80"]
    depends_on: [b]
  b:
    image: example/b
    depends_on: [api]
"""
        },
    )
    assert "hidden" not in m.model_dump_json()
    assert m.components[0].image == "${IMAGE}"
    assert m.components[0].ports[0]["published"] == "${PORT}"
    assert any("Cyclic" in w for w in m.validation.builder_readiness.blockers)
