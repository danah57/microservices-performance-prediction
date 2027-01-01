"""Shared interfaces exchanged by the platform, measurement, ML, and diagnosis workstreams."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Confidence = Literal["high", "medium", "low"]
ResultKind = Literal["measured", "calibrated", "simulated", "predicted", "assumed"]


class StrictModel(BaseModel):
    """Base model that rejects unexpected fields at component boundaries."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Thresholds(StrictModel):
    breaking_p95_ms: float = Field(default=500.0, gt=0)
    breaking_error_rate: float = Field(default=0.01, ge=0, le=1)


class ServiceDefinition(StrictModel):
    kind: Literal["application", "database"] = "application"
    workers: int = Field(default=1, ge=1)
    replicas: int = Field(default=1, ge=1)
    cpu_limit_millicores: int = Field(default=1000, ge=1)
    memory_limit_mb: int = Field(default=512, ge=1)
    connection_pool_size: int = Field(default=10, ge=1)
    timeout_ms: float = Field(default=1000.0, gt=0)
    service_time_ms: float = Field(default=50.0, ge=0)
    service_time_source: Literal["benchmark", "monitoring", "user_estimate", "default_profile"] = (
        "default_profile"
    )
    service_time_confidence: Confidence = "low"
    # Part of service_time_ms that uses CPU; the rest is waiting. None means not known.
    cpu_time_ms: float | None = Field(default=None, ge=0)
    # Requests one replica can process at once. None means not known.
    max_concurrency: int | None = Field(default=None, ge=1)
    depends_on: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_cpu_time(self) -> ServiceDefinition:
        if self.cpu_time_ms is not None and self.cpu_time_ms > self.service_time_ms:
            raise ValueError("cpu_time_ms must be <= service_time_ms")
        return self


class InfrastructureComponent(StrictModel):
    """What configuration files reveal about a component; None means not specified."""

    name: str = Field(min_length=1)
    kind: Literal["application", "database"] = "application"
    images: list[str] = Field(default_factory=list)
    replicas: int = Field(default=1, ge=1)
    cpu_request_millicores: int | None = Field(default=None, ge=1)
    memory_request_mb: int | None = Field(default=None, ge=1)
    cpu_limit_millicores: int | None = Field(default=None, ge=1)
    memory_limit_mb: int | None = Field(default=None, ge=1)
    depends_on: list[str] = Field(default_factory=list)
    dependency_evidence: dict[str, str] = Field(
        default_factory=dict, description="Dependency name to the setting that revealed it"
    )
    notes: list[str] = Field(default_factory=list)


class SystemConfig(StrictModel):
    schema_version: Literal[1] = 1
    system_name: str = Field(min_length=1)
    normal_traffic_rps: float = Field(gt=0)
    thresholds: Thresholds = Field(default_factory=Thresholds)
    services: dict[str, ServiceDefinition] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_dependencies(self) -> SystemConfig:
        declared_services = set(self.services)
        for service_name, service in self.services.items():
            missing = set(service.depends_on) - declared_services
            if missing:
                raise ValueError(
                    f"Service '{service_name}' depends on undeclared services: {sorted(missing)}"
                )
        return self


class BenchmarkRecord(StrictModel):
    """One service's result for one load level in one benchmark repeat."""

    schema_version: Literal[1] = 1
    run_id: str = Field(min_length=1)
    timestamp_utc: str = Field(min_length=1)
    scenario: str = Field(min_length=1)
    service: str = Field(min_length=1)
    load_multiplier: float = Field(gt=0)
    repeat: int = Field(ge=1)
    target_rps: float = Field(ge=0)
    achieved_rps: float = Field(ge=0)
    completed_rps: float = Field(ge=0)
    failed_rps: float = Field(ge=0)
    error_rate: float = Field(ge=0, le=1)
    mean_ms: float | None = Field(default=None, ge=0)
    p50_ms: float = Field(ge=0)
    p95_ms: float = Field(ge=0)
    p99_ms: float = Field(ge=0)
    cpu_percent: float | None = Field(default=None, ge=0)
    memory_mb: float | None = Field(default=None, ge=0)
    cpu_time_ms_per_request: float | None = Field(default=None, ge=0)
    db_wait_ms_per_request: float | None = Field(default=None, ge=0)
    downstream_wait_ms_per_request: float | None = Field(default=None, ge=0)
    connection_hold_ms_per_request: float | None = Field(default=None, ge=0)
    replicas: int = Field(default=1, ge=1)
    workers: int = Field(default=1, ge=1)
    connection_pool_size: int = Field(default=1, ge=1)
    cache_enabled: bool = False
    payment_delay_ms: float = Field(default=0, ge=0)


class SimulationRequest(StrictModel):
    """Small, service-level simulation request; intentionally not a full system twin yet."""

    service_name: str = Field(min_length=1)
    arrival_rate_rps: float = Field(gt=0)
    duration_seconds: float = Field(default=30.0, gt=0, le=3600)
    workers: int = Field(default=1, ge=1)
    mean_service_time_ms: float = Field(gt=0)
    timeout_ms: float | None = Field(default=None, gt=0)


class SimulationResult(StrictModel):
    service_name: str
    arrival_rate_rps: float
    requests_generated: int = Field(ge=0)
    requests_completed: int = Field(ge=0)
    requests_timed_out: int = Field(ge=0)
    p50_ms: float = Field(ge=0)
    p95_ms: float = Field(ge=0)
    p99_ms: float = Field(ge=0)
    error_rate: float = Field(ge=0, le=1)
    max_queue_length: int = Field(ge=0)


class PredictionRequest(StrictModel):
    """Interface for the ML calibration component to supply inferred service costs."""

    system_name: str = Field(min_length=1)
    scenario: str = Field(min_length=1)
    load_multiplier: float = Field(gt=0)
    service_costs_ms: dict[str, float] = Field(min_length=1)
    configuration: dict[str, int | float | bool | str] = Field(default_factory=dict)


class ServicePrediction(StrictModel):
    service: str
    predicted_breaking_load_multiplier: float | None = Field(default=None, gt=0)
    predicted_p95_ms: float = Field(ge=0)
    predicted_error_rate: float = Field(ge=0, le=1)


class PredictionResponse(StrictModel):
    system_name: str
    model_version: str
    predictions: list[ServicePrediction]
    predicted_first_failure: str | None = None
    assumptions: list[str] = Field(default_factory=list)


class FixRecommendation(StrictModel):
    """Evidence-carrying recommendation; not an unconstrained LLM output."""

    fix_id: str
    title: str
    rationale: str
    evidence: list[str] = Field(min_length=1)
    expected_effect: str
    estimated_cost_low: float = Field(ge=0)
    estimated_cost_high: float = Field(ge=0)
    estimated_avoided_loss_low: float = Field(ge=0)
    estimated_avoided_loss_high: float = Field(ge=0)
    uncertainty_note: str

    @model_validator(mode="after")
    def validate_ranges(self) -> FixRecommendation:
        if self.estimated_cost_high < self.estimated_cost_low:
            raise ValueError("estimated_cost_high must be >= estimated_cost_low")
        if self.estimated_avoided_loss_high < self.estimated_avoided_loss_low:
            raise ValueError(
                "estimated_avoided_loss_high must be >= estimated_avoided_loss_low"
            )
        return self


# --- Topology (Role 1) ---


class TopologyEdge(StrictModel):
    source: str = Field(min_length=1)
    target: str = Field(min_length=1)
    evidence: str = Field(min_length=1, description="Why this dependency is believed to exist")


class Topology(StrictModel):
    system_name: str = Field(min_length=1)
    nodes: list[str] = Field(min_length=1)
    edges: list[TopologyEdge] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_edges(self) -> Topology:
        unknown = {name for edge in self.edges for name in (edge.source, edge.target)}
        unknown -= set(self.nodes)
        if unknown:
            raise ValueError(f"Edges refer to unknown nodes: {sorted(unknown)}")
        return self


# --- Calibration (Role 2) ---


class CalibratedService(StrictModel):
    """Values estimated from measurements; None means the data could not support one."""

    result_kind: Literal["calibrated"] = "calibrated"
    service: str = Field(min_length=1)
    service_time_ms: float = Field(ge=0)
    cpu_time_ms: float | None = Field(default=None, ge=0)
    max_concurrency: int | None = Field(default=None, ge=1)
    capacity_rps: float | None = Field(default=None, gt=0)
    confidence: Confidence
    run_ids: list[str] = Field(min_length=1)
    notes: list[str] = Field(default_factory=list)


class CalibrationReport(StrictModel):
    system_name: str = Field(min_length=1)
    services: list[CalibratedService] = Field(default_factory=list)
    uncalibrated: dict[str, str] = Field(
        default_factory=dict, description="Service name to the reason it was not calibrated"
    )


# --- Multi-service simulation (Role 3) ---


class TrafficSpike(StrictModel):
    start_seconds: float = Field(ge=0)
    duration_seconds: float = Field(gt=0)
    multiplier: float = Field(gt=0)


class ServiceFailure(StrictModel):
    service: str = Field(min_length=1)
    start_seconds: float = Field(default=0, ge=0)
    duration_seconds: float = Field(gt=0)


class SimulationScenario(StrictModel):
    name: str = Field(min_length=1)
    arrival_rate_rps: float = Field(gt=0)
    duration_seconds: float = Field(default=60.0, gt=0, le=3600)
    spikes: list[TrafficSpike] = Field(default_factory=list)
    failures: list[ServiceFailure] = Field(default_factory=list)
    seed: int = 0


class SystemSimulationRequest(StrictModel):
    system: SystemConfig
    entry_service: str = Field(min_length=1)
    scenario: SimulationScenario
    excluded_services: list[str] = Field(
        default_factory=list,
        description="Declared services that requests do not call, such as an unused database",
    )

    @model_validator(mode="after")
    def validate_service_names(self) -> SystemSimulationRequest:
        named = {self.entry_service, *self.excluded_services}
        named |= {failure.service for failure in self.scenario.failures}
        unknown = named - set(self.system.services)
        if unknown:
            raise ValueError(f"Unknown services: {sorted(unknown)}")
        if self.entry_service in self.excluded_services:
            raise ValueError("entry_service cannot be excluded")
        return self


class ServiceSimulationStats(StrictModel):
    service: str = Field(min_length=1)
    throughput_rps: float = Field(ge=0)
    utilization: float = Field(ge=0, le=1)
    mean_queue_wait_ms: float = Field(ge=0)
    max_queue_length: int = Field(ge=0)
    error_rate: float = Field(ge=0, le=1)


class SystemSimulationResult(StrictModel):
    result_kind: Literal["simulated"] = "simulated"
    scenario: str = Field(min_length=1)
    arrival_rate_rps: float = Field(gt=0)
    requests_generated: int = Field(ge=0)
    requests_succeeded: int = Field(ge=0)
    throughput_rps: float = Field(ge=0)
    mean_ms: float = Field(ge=0)
    p95_ms: float = Field(ge=0)
    p99_ms: float = Field(ge=0)
    error_rate: float = Field(ge=0, le=1)
    services: list[ServiceSimulationStats]
    assumptions: list[str] = Field(default_factory=list)


class CapacityResult(StrictModel):
    result_kind: Literal["simulated"] = "simulated"
    max_safe_rps: float | None = Field(
        default=None, gt=0, description="None when no tested level met the thresholds"
    )
    tested_up_to_rps: float = Field(gt=0)
    first_saturated_service: str | None = None


# --- Twin accuracy (Role 2) ---


class TwinValidationPoint(StrictModel):
    """Simulated and measured p95 for the entry service at one traffic level."""

    target_rps: float = Field(gt=0)
    measured_p95_ms: float = Field(gt=0)
    simulated_p95_ms: float = Field(ge=0)
    error_percent: float = Field(ge=0)


class TwinValidationReport(StrictModel):
    points: list[TwinValidationPoint] = Field(min_length=1)
    calibration_run_ids: list[str] = Field(min_length=1)
    validation_run_ids: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_split(self) -> TwinValidationReport:
        shared = set(self.calibration_run_ids) & set(self.validation_run_ids)
        if shared:
            raise ValueError(f"Runs used for both calibration and validation: {sorted(shared)}")
        return self


# --- ML and AIOps (Role 4) ---


class MLPrediction(StrictModel):
    result_kind: Literal["predicted"] = "predicted"
    service: str = Field(min_length=1)
    target_rps: float = Field(ge=0)
    p95_ms: float = Field(ge=0)
    throughput_rps: float = Field(ge=0)
    error_rate: float = Field(ge=0, le=1)
    within_training_range: bool = Field(
        description="False means the model is extrapolating; prefer the simulator"
    )
    model_version: str = Field(min_length=1)


class ModelEvaluation(StrictModel):
    target: Literal["p95_ms", "throughput_rps", "error_rate"]
    mae: float = Field(ge=0)
    rmse: float = Field(ge=0)
    r2: float | None = Field(default=None, le=1, description="None when it is undefined")
    train_run_ids: list[str] = Field(min_length=1)
    test_run_ids: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_split(self) -> ModelEvaluation:
        shared = set(self.train_run_ids) & set(self.test_run_ids)
        if shared:
            raise ValueError(f"Runs used for both training and testing: {sorted(shared)}")
        return self


class AnomalyResult(StrictModel):
    run_id: str = Field(min_length=1)
    service: str = Field(min_length=1)
    score: float = Field(description="Higher means more unusual")
    is_anomaly: bool
    evidence: list[str] = Field(default_factory=list)


class Bottleneck(StrictModel):
    service: str = Field(min_length=1)
    severity: Literal["low", "medium", "high", "critical"]
    likely_cause: str = Field(min_length=1)
    evidence: list[str] = Field(min_length=1)
    evidence_kinds: list[ResultKind] = Field(min_length=1)
    expected_impact: str = Field(min_length=1)
    confidence: Confidence


class ConfigurationChange(StrictModel):
    service: str = Field(min_length=1)
    setting: Literal[
        "replicas",
        "cpu_limit_millicores",
        "memory_limit_mb",
        "connection_pool_size",
        "max_concurrency",
        "service_time_ms",
        "cpu_time_ms",
    ]
    new_value: float = Field(gt=0)
    assumption: str = Field(min_length=1, description="How this change affects performance")


class WhatIfRequest(StrictModel):
    baseline: SystemSimulationRequest
    changes: list[ConfigurationChange] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_changed_services(self) -> WhatIfRequest:
        unknown = {change.service for change in self.changes}
        unknown -= set(self.baseline.system.services)
        if unknown:
            raise ValueError(f"Changes refer to unknown services: {sorted(unknown)}")
        return self


class WhatIfResult(StrictModel):
    changes: list[ConfigurationChange] = Field(min_length=1)
    baseline: SystemSimulationResult
    proposed: SystemSimulationResult
    remaining_limitations: list[str] = Field(default_factory=list)


# --- Business impact (Role 1) ---


class BusinessAssumptions(StrictModel):
    """Supplied by the user; never measured by the platform."""

    average_order_value: float = Field(ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    orders_per_request: float = Field(default=1.0, ge=0, le=1)
    expected_rps: float = Field(gt=0)


class BusinessImpactEstimate(StrictModel):
    result_kind: Literal["assumed"] = "assumed"
    orders_at_risk_per_hour: float = Field(ge=0)
    revenue_at_risk_per_hour: float = Field(ge=0)
    assumptions: BusinessAssumptions
    notes: list[str] = Field(default_factory=list)
