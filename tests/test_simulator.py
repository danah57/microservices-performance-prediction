from digital_twin.contracts import SimulationRequest
from digital_twin.simulation.service_queue import simulate_service


def test_low_load_has_no_queue_for_capacity_headroom() -> None:
    result = simulate_service(
        SimulationRequest(
            service_name="checkout",
            arrival_rate_rps=5,
            duration_seconds=2,
            workers=2,
            mean_service_time_ms=50,
            timeout_ms=500,
        )
    )
    assert result.requests_generated >= 9
    assert result.requests_completed == result.requests_generated
    assert result.p95_ms == 50
    assert result.error_rate == 0


def test_overloaded_service_forms_a_queue_and_can_timeout() -> None:
    result = simulate_service(
        SimulationRequest(
            service_name="checkout",
            arrival_rate_rps=80,
            duration_seconds=1,
            workers=1,
            mean_service_time_ms=50,
            timeout_ms=100,
        )
    )
    assert result.max_queue_length > 0
    assert result.p95_ms > 100
    assert result.requests_timed_out > 0
    assert result.error_rate > 0
