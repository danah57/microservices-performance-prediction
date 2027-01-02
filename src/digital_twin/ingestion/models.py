"""Public, deployment-neutral InfraTwin infrastructure contract."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Source(Model):
    source_file: str
    resource_kind: str
    resource_name: str
    property_path: str = "$"
    discovery_method: Literal[
        "explicit", "inferred", "defaulted", "unknown", "client_confirmed"
    ] = "explicit"
    confidence: Literal["high", "medium", "low", "unknown"] = "high"

    def at(self, path: str, method: str = "explicit") -> "Source":
        confidence = {"unknown": "unknown", "defaulted": "low", "inferred": "medium"}.get(
            method, "high"
        )
        return self.model_copy(
            update=dict(property_path=path, discovery_method=method, confidence=confidence)
        )


class Entity(Model):
    id: str = Field(min_length=1)
    source_metadata: Source
    property_sources: dict[str, Source] = Field(default_factory=dict)


class Resources(Model):
    cpu_millicores: float | None = Field(None, ge=0)
    memory_bytes: int | None = Field(None, ge=0)
    storage_bytes: int | None = Field(None, ge=0)


class Replicas(Model):
    desired: int | None = Field(None, ge=0)
    minimum: int | None = Field(None, ge=0)
    maximum: int | None = Field(None, ge=0)


class Component(Entity):
    name: str = Field(min_length=1)
    type: Literal[
        "application",
        "frontend",
        "backend",
        "database",
        "cache",
        "load_balancer",
        "message_broker",
        "storage",
        "monitoring",
        "other",
    ] = "other"
    platform: Literal["kubernetes", "docker_compose"]
    image: str | None = None
    build: dict | None = None
    replicas: Replicas = Field(default_factory=Replicas)
    ports: list[dict] = Field(default_factory=list)
    resources: dict[Literal["requests", "limits"], Resources] = Field(
        default_factory=lambda: {"requests": Resources(), "limits": Resources()}
    )
    environment: list[dict] = Field(default_factory=list)
    healthcheck: dict | None = None
    volumes: list[dict] = Field(default_factory=list)
    networks: list[str] = Field(default_factory=list)
    command: list[str] | str | None = None
    entrypoint: list[str] | str | None = None
    restart_policy: str | None = None
    scaling: dict | None = None
    availability: dict | None = None
    platform_specific_config: dict = Field(default_factory=dict)


class Connection(Entity):
    source: str
    target: str
    relationship: str
    protocol: str | None = None
    port: int | str | None = None
    traffic_distribution: dict | None = None
    discovery_method: str


class Network(Entity):
    name: str
    driver: str | None = None
    members: list[str] = Field(default_factory=list)
    configuration: dict = Field(default_factory=dict)


class Volume(Entity):
    name: str
    type: str | None = None
    persistent: bool | None = None
    capacity: str | None = None
    mount_paths: list[str] = Field(default_factory=list)
    access_mode: list[str] = Field(default_factory=list)
    configuration: dict = Field(default_factory=dict)


class Workload(Model):
    expected_rps: float | None = Field(None, ge=0)
    peak_rps: float | None = Field(None, ge=0)
    concurrent_users: int | None = Field(None, ge=0)
    request_types: list[str] = Field(default_factory=list)
    read_write_ratio: float | str | None = None
    traffic_pattern: str | None = None
    request_distribution: dict[str, float] | None = None


class Performance(Model):
    component_id: str
    capacity_rps: float | None = Field(None, ge=0)
    average_processing_time_ms: float | None = Field(None, ge=0)
    p95_latency_ms: float | None = Field(None, ge=0)
    cpu_usage_percent: float | None = Field(None, ge=0)
    memory_usage_mb: float | None = Field(None, ge=0)
    database_query_time_ms: float | None = Field(None, ge=0)
    error_rate: float | None = Field(None, ge=0, le=1)
    max_connections: int | None = Field(None, ge=0)
    source: str = Field(min_length=1)
    confidence: str | None = None
    benchmark_environment: str | None = None


class Readiness(Model):
    ready: bool = False
    blockers: list[str] = Field(default_factory=list)
    components: dict[str, str] = Field(default_factory=dict)


class Validation(Model):
    status: Literal["valid", "needs_review", "invalid"] = "invalid"
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    unsupported_resources: list[Source] = Field(default_factory=list)
    builder_readiness: Readiness = Field(default_factory=Readiness)
    digital_twin_readiness: Readiness = Field(default_factory=Readiness)
    calibration: Literal["uncalibrated", "profiles_supplied"] = "uncalibrated"


class Infrastructure(Model):
    schema_version: Literal["1.0"] = "1.0"
    infrastructure_id: str
    name: str
    source_files: list[str] = Field(default_factory=list)
    components: list[Component] = Field(default_factory=list)
    connections: list[Connection] = Field(default_factory=list)
    networks: list[Network] = Field(default_factory=list)
    volumes: list[Volume] = Field(default_factory=list)
    deployment_metadata: dict[str, Any] = Field(default_factory=dict)
    workload_profile: Workload | None = None
    performance_profiles: list[Performance] = Field(default_factory=list)
    validation: Validation = Field(default_factory=Validation)
