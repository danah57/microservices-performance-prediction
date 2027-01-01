"""First service-level discrete-event queue model.

This is an MVP baseline, not yet the calibrated whole-system simulator described in the proposal.
It assumes a deterministic service time and a fixed number of identical workers.
"""

import math

import simpy

from digital_twin.contracts import SimulationRequest, SimulationResult


def _percentile(samples: list[float], percentile: float) -> float:
    if not samples:
        return 0.0
    ordered = sorted(samples)
    index = max(0, math.ceil((percentile / 100.0) * len(ordered)) - 1)
    return round(ordered[index], 3)


def simulate_service(request: SimulationRequest) -> SimulationResult:
    """Simulate one service queue, returning latency and timeout estimates."""
    env = simpy.Environment()
    workers = simpy.Resource(env, capacity=request.workers)
    latencies_ms: list[float] = []
    timed_out = 0
    max_queue_length = 0
    generated = 0
    service_seconds = request.mean_service_time_ms / 1000.0

    def serve(arrival_time: float):
        nonlocal timed_out, max_queue_length
        with workers.request() as worker_request:
            max_queue_length = max(max_queue_length, len(workers.queue))
            yield worker_request
            yield env.timeout(service_seconds)
            latency_ms = (env.now - arrival_time) * 1000.0
            latencies_ms.append(latency_ms)
            if request.timeout_ms is not None and latency_ms > request.timeout_ms:
                timed_out += 1

    def arrivals():
        nonlocal generated
        interarrival_seconds = 1.0 / request.arrival_rate_rps
        while env.now < request.duration_seconds:
            arrival_time = env.now
            generated += 1
            env.process(serve(arrival_time))
            yield env.timeout(interarrival_seconds)

    env.process(arrivals())
    # Run through the final completion so queued requests are not silently dropped.
    env.run()

    completed = len(latencies_ms)
    error_rate = (timed_out / completed) if completed else 0.0
    return SimulationResult(
        service_name=request.service_name,
        arrival_rate_rps=request.arrival_rate_rps,
        requests_generated=generated,
        requests_completed=completed,
        requests_timed_out=timed_out,
        p50_ms=_percentile(latencies_ms, 50),
        p95_ms=_percentile(latencies_ms, 95),
        p99_ms=_percentile(latencies_ms, 99),
        error_rate=round(error_rate, 6),
        max_queue_length=max_queue_length,
    )
