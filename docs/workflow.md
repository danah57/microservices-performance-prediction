# InfraTwin AI workflow

InfraTwin AI helps engineers see how an online system will behave under load before it reaches production: which service fails first, at what traffic, and which change helps.

This page describes the target workflow. The README shows which parts exist today.

| Stage | What happens | Owner | Output |
|---|---|---|---|
| 1. Infrastructure upload | Upload Kubernetes YAML | Role 1 | `InfrastructureComponent` list |
| 2. Parsing and topology | Extract services, replicas, resources and dependencies | Role 1 | `SystemConfig`, `Topology` |
| 3. Real benchmarking | Generate load with Locust, collect metrics with Prometheus | Role 2 | `BenchmarkRecord` dataset |
| 4. Twin calibration | Fit CPU time, waiting time, concurrency and capacity to the measurements | Role 2 | `CalibrationReport` |
| 5. Multi-service simulation | Simulate traffic, failures, queues and changes with SimPy | Role 3 | `SystemSimulationResult`, `CapacityResult` |
| 6. AI/ML analysis | Predict performance, detect anomalies, find the likely bottleneck | Role 4 | `MLPrediction`, `AnomalyResult`, `Bottleneck` |
| 7. Recommendations and what-if | Propose a fix and simulate its effect | Role 4, using Role 3's simulator | `FixRecommendation`, `WhatIfResult` |
| 8. Business impact and dashboard | Show technical results and orders at risk | Roles 1 and 5 | `BusinessImpactEstimate`, dashboard |

## Rules

- Dependencies come from configuration evidence or from the user. Unknown relationships are shown as unknown, never guessed.
- Every calibrated value keeps its source and confidence.
- ML models train on real benchmarks only, and are evaluated on separate runs. Simulated data is never presented as measured data.
- Revenue at risk = orders at risk x average order value. It is an estimate based on the user's assumptions.

## Traffic levels

Normal traffic for the demo shop is 10 requests per second (RPS).

| Use | Levels |
|---|---|
| Calibration and ML training | 10, 20 and 30 RPS (1x-3x) |
| Validation only | 40, 50 and 60 RPS (4x-6x) |

Random forests cannot extrapolate, so their predictions at 40-60 RPS are outside the training range. Use the simulator there. To evaluate the ML model itself, hold out separate repeats at 10-30 RPS.

## Proving the twin is accurate

1. Calibrate with the 10-30 RPS runs.
2. Simulate 40, 50 and 60 RPS with the same configuration.
3. Compare simulated p95 with measured p95 from runs not used for calibration.
4. Report the error at each level, including misses: `abs(simulated - measured) / measured x 100`.

Target: within 30% of measured p95. Results are stored in a `TwinValidationReport`.

## Dashboard pages

| Page | What the user does |
|---|---|
| 1. Infrastructure | Upload YAML, inspect services, view the topology |
| 2. Benchmark & Twin | Run benchmarks, review measurements, calibration and twin accuracy |
| 3. Simulation | Configure and run traffic scenarios |
| 4. Analysis & Fixes | View predictions, anomalies, bottlenecks, fixes and what-if results |
| 5. Business Impact | Compare orders and revenue at risk before and after a fix |
