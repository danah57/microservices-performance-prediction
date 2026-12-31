import pytest
from pydantic import ValidationError

from digital_twin.contracts import BenchmarkRecord, FixRecommendation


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
