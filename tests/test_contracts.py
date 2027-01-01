import pytest
from pydantic import ValidationError

from digital_twin.contracts import (
    BenchmarkRecord,
    FixRecommendation,
    ModelEvaluation,
    ServiceDefinition,
    SystemSimulationRequest,
    Topology,
    TwinValidationReport,
    WhatIfRequest,
)


def sample_record() -> dict[str, object]:
    return {
        "run_id": "run-001",
        "timestamp_utc": "2026-12-31T10:00:00Z",
        "scenario": "baseline",
        "service": "checkout",
        "load_multiplier": 2.0,
        "repeat": 1,
        "target_rps": 20,
        "achieved_rps": 19.8,
        "completed_rps": 19.5,
        "failed_rps": 0.3,
        "error_rate": 0.015,
        "p50_ms": 80,
        "p95_ms": 180,
        "p99_ms": 250,
    }


def test_benchmark_record_accepts_minimum_core_fields() -> None:
    row = BenchmarkRecord.model_validate(sample_record())
    assert row.service == "checkout"
    assert row.replicas == 1
    assert row.cache_enabled is False


def test_benchmark_record_rejects_invalid_error_rate() -> None:
    data = sample_record()
    data["error_rate"] = 1.2
    with pytest.raises(ValidationError):
        BenchmarkRecord.model_validate(data)


def test_fix_cost_ranges_must_be_ordered() -> None:
    with pytest.raises(ValidationError, match="estimated_cost_high"):
        FixRecommendation(
            fix_id="increase-pool",
            title="Increase connection pool",
            rationale="Measured connection waiting is high.",
            evidence=["checkout db_wait_ms_per_request is elevated"],
            expected_effect="Lower connection wait under the tested workload.",
            estimated_cost_low=100,
            estimated_cost_high=50,
            estimated_avoided_loss_low=200,
            estimated_avoided_loss_high=300,
            uncertainty_note="Based on synthetic benchmark data.",
        )


def simulation_request(**overrides: object) -> dict[str, object]:
    return {
        "system": {
            "system_name": "shop",
            "normal_traffic_rps": 10,
            "services": {"checkout": {"depends_on": ["payment"]}, "payment": {}},
        },
        "entry_service": "checkout",
        "scenario": {"name": "baseline", "arrival_rate_rps": 10},
        **overrides,
    }


def test_cpu_time_cannot_exceed_service_time() -> None:
    with pytest.raises(ValidationError, match="cpu_time_ms"):
        ServiceDefinition(service_time_ms=10, cpu_time_ms=11)


def test_topology_edges_must_use_known_nodes() -> None:
    edge = {"source": "checkout", "target": "missing", "evidence": "PAYMENT_URL"}
    with pytest.raises(ValidationError, match="unknown nodes"):
        Topology.model_validate({"system_name": "shop", "nodes": ["checkout"], "edges": [edge]})


@pytest.mark.parametrize(
    "overrides",
    [
        {"entry_service": "missing"},
        {"excluded_services": ["missing"]},
        {
            "scenario": {
                "name": "failure",
                "arrival_rate_rps": 10,
                "failures": [{"service": "missing", "duration_seconds": 5}],
            }
        },
    ],
)
def test_simulation_rejects_unknown_services(overrides: dict[str, object]) -> None:
    with pytest.raises(ValidationError, match="Unknown services"):
        SystemSimulationRequest.model_validate(simulation_request(**overrides))


def test_what_if_rejects_changes_to_unknown_services() -> None:
    change = {
        "service": "missing",
        "setting": "replicas",
        "new_value": 2,
        "assumption": "Traffic is spread evenly.",
    }
    with pytest.raises(ValidationError, match="unknown services"):
        WhatIfRequest.model_validate({"baseline": simulation_request(), "changes": [change]})


def test_training_and_test_runs_must_be_separate() -> None:
    with pytest.raises(ValidationError, match="both training and testing"):
        ModelEvaluation(
            target="p95_ms", mae=1, rmse=1, r2=0.5, train_run_ids=["a", "b"], test_run_ids=["b"]
        )


def test_calibration_and_validation_runs_must_be_separate() -> None:
    point = {
        "target_rps": 40,
        "measured_p95_ms": 100,
        "simulated_p95_ms": 110,
        "error_percent": 10,
    }
    with pytest.raises(ValidationError, match="both calibration and validation"):
        TwinValidationReport.model_validate(
            {"points": [point], "calibration_run_ids": ["a"], "validation_run_ids": ["a"]}
        )
