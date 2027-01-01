from pathlib import Path

import pytest

from digital_twin.ingestion.kubernetes import load_kubernetes_manifests
from digital_twin.ingestion.system_yaml import load_system_config
from digital_twin.twin.generator import generate_twin

DEMO = Path(__file__).resolve().parents[2] / "examples" / "demo_shop"

MANIFEST = """
apiVersion: apps/v1
kind: Deployment
metadata: {name: api}
spec:
  replicas: 3
  template:
    metadata: {labels: {app: api}}
    spec:
      containers:
        - name: api
          image: registry.local:5000/team/api:1.0
          env:
            - {name: DATABASE_URL, value: "postgresql://cache:pw@db.default.svc.cluster.local/cache"}
            - {name: CACHE_LABEL, value: cache}
            - {name: PARTNER_URL, value: "https://cache.example.com"}
            - {name: SECRET_URL, valueFrom: {secretKeyRef: {name: s, key: k}}}
          resources:
            requests: {cpu: 250m}
            limits: {memory: 1Gi}
---
apiVersion: apps/v1
kind: StatefulSet
metadata: {name: main-database}
spec:
  template:
    metadata: {labels: {app: db}}
    spec:
      containers:
        - {name: db, image: "postgres:16"}
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: cache}
spec:
  template:
    metadata: {labels: {app: cache}}
    spec:
      containers:
        - {name: cache, image: "redis:7"}
---
apiVersion: v1
kind: Service
metadata: {name: db}
spec: {selector: {app: db}}
---
apiVersion: v1
kind: Service
metadata: {name: cache}
spec: {selector: {app: cache}}
"""


@pytest.fixture
def components(tmp_path):
    path = tmp_path / "app.yaml"
    path.write_text(MANIFEST, encoding="utf-8")
    return {item.name: item for item in load_kubernetes_manifests(path)}


def test_resources_and_gaps_are_extracted(components) -> None:
    api = components["api"]
    assert (api.replicas, api.cpu_limit_millicores, api.memory_limit_mb) == (3, 250, 1024)
    assert (api.cpu_request_millicores, api.memory_request_mb) == (250, None)
    assert api.images == ["registry.local:5000/team/api:1.0"]
    assert any("no cpu limit; using its request" in note for note in api.notes)
    assert any("SECRET_URL" in note for note in api.notes)
    assert components["main-database"].kind == "database"
    assert components["main-database"].cpu_limit_millicores is None


def test_only_in_cluster_hosts_become_dependencies(components) -> None:
    # Resolved through the Service selector; credentials, labels and external hosts are ignored.
    assert components["api"].depends_on == ["main-database"]
    assert components["api"].dependency_evidence == {
        "main-database": "environment variable DATABASE_URL"
    }


def test_generated_twin_marks_service_times_as_estimates(components) -> None:
    twin = generate_twin("demo", 10, list(components.values()), {"api": "ml_inference"})
    assert twin.services["api"].service_time_ms == 300
    assert twin.services["api"].service_time_source == "default_profile"
    assert twin.services["api"].service_time_confidence == "low"


def test_unknown_profile_is_rejected(components) -> None:
    with pytest.raises(ValueError, match="Unknown performance profile"):
        generate_twin("demo", 10, list(components.values()), {"api": "typo"})


def test_manifest_without_workloads_is_rejected(tmp_path) -> None:
    path = tmp_path / "empty.yaml"
    path.write_text("kind: ConfigMap\nmetadata: {name: x}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="No Deployment or StatefulSet"):
        load_kubernetes_manifests(path)


def test_demo_manifests_match_the_demo_system_config() -> None:
    twin = generate_twin("demo-shop", 10, load_kubernetes_manifests(DEMO / "k8s"))
    expected = load_system_config(DEMO / "system.yaml")
    assert set(twin.services) == set(expected.services)
    for name, service in twin.services.items():
        reference = expected.services[name]
        assert service.kind == reference.kind
        assert set(service.depends_on) == set(reference.depends_on)
        assert service.cpu_limit_millicores == reference.cpu_limit_millicores
        assert service.memory_limit_mb == reference.memory_limit_mb
