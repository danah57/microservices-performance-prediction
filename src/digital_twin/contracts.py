"""Shared interfaces exchanged by the platform, measurement, ML, and diagnosis workstreams."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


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
    service_time_confidence: Literal["high", "medium", "low"] = "low"
    depends_on: list[str] = Field(default_factory=list)


class InfrastructureComponent(StrictModel):
    """What configuration files reveal about a component; None means not specified."""

    name: str = Field(min_length=1)
    kind: Literal["application", "database"] = "application"
    replicas: int = Field(default=1, ge=1)
    cpu_limit_millicores: int | None = Field(default=None, ge=1)
    memory_limit_mb: int | None = Field(default=None, ge=1)
    depends_on: list[str] = Field(default_factory=list)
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
