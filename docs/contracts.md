# Shared contracts (v1)

The canonical Python models are in `src/digital_twin/contracts.py`; the canonical example system is `examples/demo_shop/system.yaml`.

## System configuration

`SystemConfig` defines the named system, nominal traffic, breaking thresholds, and per-node settings. `depends_on` entries must match keys in `services`. `ServiceDefinition` includes kind, workers, replicas, CPU/memory limits, pool size, timeout, expected service time, and dependencies.

`service_time_source` records where the service time came from (`benchmark`, `monitoring`, `user_estimate` or `default_profile`) and `service_time_confidence` how far to trust it (`high`, `medium` or `low`). Update both whenever the value changes. They default to `default_profile` and `low`.

`timeout_ms` is how long a caller waits for this service before giving up. In the demo shop, Checkout waits 2 s for Catalog and Payment, and services wait 2 s for `postgres`. The shop applies the limit to each step, such as connecting or waiting for a reply, so a whole call can take a little longer. Checkout's own value is an assumption, because load tests set no limit.

## Infrastructure ingestion

Parsers return `InfrastructureComponent` objects containing only what the configuration files state. `None` means not specified, and `notes` lists anything the parser could not determine. The twin generator turns them into a `SystemConfig`. Memory values are in MiB.

## Benchmark dataset

One `BenchmarkRecord` is one **service × load level × scenario × repeat**. The required identity and outcome fields are validated. Resource-cost fields may be null only when a metric was not measured; do not replace missing values with zero. Use UTC timestamps and consistent units (`*_ms`, `*_rps`, `*_percent`, `*_mb`).

## Module interfaces

These are the agreed entry points. Each owner implements theirs with this signature, so other roles can test against a fake until it is merged. Role 1's ingestion and twin functions exist today.

| Role | Function | Returns |
|---|---|---|
| 1 | `ingestion.kubernetes.load_kubernetes_manifests(path)` | `list[InfrastructureComponent]` |
| 1 | `twin.generator.generate_twin(system_name, normal_traffic_rps, components, profiles)` | `SystemConfig` |
| 1 | `twin.topology.build_topology(system_name, components)` | `Topology` |
| 1 | `twin.topology.load_call_map(path, topology)` | `CallMap`, see `docs/topology.md` |
| 2 | `benchmarking.runner.run_benchmark(system, load_multipliers, repeats)` | `list[BenchmarkRecord]` |
| 2 | `performance.calibration.calibrate(system, records)` | `CalibrationReport` |
| 2 | `performance.calibration.apply_calibration(system, report)` | `SystemConfig` |
| 2 | `performance.accuracy.compare_with_measurements(simulations, records, calibration_run_ids)` | `TwinValidationReport` |
| 3 | `simulation.multi_service.simulate_system(request)` | `SystemSimulationResult` |
| 3 | `simulation.capacity.find_max_safe_traffic(request, max_rps)` | `CapacityResult` |
| 4 | `analysis.ml.performance_predictor.predict(model, system, target_rps)` | `list[MLPrediction]` |
| 4 | `analysis.ml.anomaly_detector.detect(records)` | `list[AnomalyResult]` |
| 4 | `analysis.bottlenecks.find_bottlenecks(simulation, records, predictions)` | `list[Bottleneck]` |
| 4 | `recommendations.fixes.recommend(system, bottlenecks)` | `list[FixRecommendation]` |
| 4 | `recommendations.what_if.compare(request)` | `WhatIfResult` |
| 1 | `analysis.business_impact.estimate(simulation, assumptions)` | `BusinessImpactEstimate` |

## Where values come from

Results are labelled `measured`, `calibrated`, `simulated`, `predicted` or `assumed`. Keep the label when passing a result on, and show it in the dashboard. A `BenchmarkRecord` is always measured.

## Service time, CPU time and concurrency

`service_time_ms` is the time a service spends on a request, excluding time spent waiting for the services it calls. `cpu_time_ms` is the part that uses CPU; the rest is waiting, for example on a timer or a disk. `max_concurrency` is how many requests one replica can process at once.

The distinction matters because an asynchronous service can wait for many requests at the same time, but can only use its CPU for one at a time. Treating all service time as busy time predicts failures at loads the real service handles easily.

## Simulator interface

`SimulationRequest` and `SimulationResult` belong to the original single-service model. Use `SystemSimulationRequest` and `SystemSimulationResult` for the whole system.

List declared services that requests never call in `excluded_services`. The demo shop has none: Catalog reads products from `postgres` and Checkout saves orders there. Benchmarks call Checkout directly, so use it as `entry_service`; the frontend is then not simulated.

`postgres` exposes no Prometheus metrics, so its service time cannot be measured directly yet.

`SimulationRequest` currently describes a single service with fixed mean service time and a fixed worker count. `SimulationResult` returns generated/completed/timed-out requests, latency percentiles, error rate, and maximum waiting queue length. This interface is intentionally a first vertical slice; it is not yet the proposal's complete multi-service twin with connection pools and dependency propagation.

## Prediction interface

`PredictionRequest` carries a system name, scenario, load multiplier, per-service calibrated costs, and configuration settings. `PredictionResponse` carries per-service p95/error predictions, optional breaking-load multipliers, and the predicted first failure. `MLPrediction` carries a trained model's output. Random forests cannot extrapolate, so `within_training_range` must be false for loads above those used in training; use the simulator there.

## Diagnosis interface

A `FixRecommendation` must include evidence and an uncertainty note, with ordered cost and avoided-loss ranges. Recommendations should originate from benchmark metrics and simulator evaluations. An LLM can summarize supplied evidence, but should not invent evidence, performance impact, or financial values.

## Breaking point definition

Initial proposal threshold: a service is considered broken at the lowest load multiplier for which `p95_ms > 500` **or** `error_rate > 0.01`. Confirm this threshold before formal runs and do not tune it after inspecting validation results.
