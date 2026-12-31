# Shared contracts (v1)

The canonical Python models are in `src/digital_twin/contracts.py`; the canonical example system is `configs/system.yaml`.

## System configuration

`SystemConfig` defines the named system, nominal traffic, breaking thresholds, and per-node settings. `depends_on` entries must match keys in `services`. `ServiceDefinition` includes kind, workers, replicas, CPU/memory limits, pool size, timeout, expected service time, and dependencies.

## Benchmark dataset

One `BenchmarkRecord` is one **service × load level × scenario × repeat**. The required identity and outcome fields are validated. Resource-cost fields may be null only when a metric was not measured; do not replace missing values with zero. Use UTC timestamps and consistent units (`*_ms`, `*_rps`, `*_percent`, `*_mb`).

## Simulator interface

`SimulationRequest` currently describes a single service with fixed mean service time and a fixed worker count. `SimulationResult` returns generated/completed/timed-out requests, latency percentiles, error rate, and maximum waiting queue length. This interface is intentionally a first vertical slice; it is not yet the proposal's complete multi-service twin with connection pools and dependency propagation.

## Prediction interface

`PredictionRequest` carries a system name, scenario, load multiplier, per-service calibrated costs, and configuration settings. `PredictionResponse` carries per-service p95/error predictions, optional breaking-load multipliers, and the predicted first failure.

## Diagnosis interface

A `FixRecommendation` must include evidence and an uncertainty note, with ordered cost and avoided-loss ranges. Recommendations should originate from benchmark metrics and simulator evaluations. An LLM can summarize supplied evidence, but should not invent evidence, performance impact, or financial values.

## Breaking point definition

Initial proposal threshold: a service is considered broken at the lowest load multiplier for which `p95_ms > 500` **or** `error_rate > 0.01`. Confirm this threshold before formal runs and do not tune it after inspecting validation results.
