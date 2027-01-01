# Five-day MVP plan

The goal is one complete working scenario:

**Upload YAML -> Benchmark -> Calibrate -> Simulate -> Identify bottleneck -> Recommend fix -> Compare before and after**

Everything else is secondary until this works reliably. See `docs/workflow.md` for the stages, `docs/contracts.md` for module interfaces and `CONTRIBUTING.md` for file ownership.

## Day 1: everyone
- Agree on the shared contracts, interfaces and repository structure.
- Start the full stack in Docker and confirm that Prometheus reports CPU and memory for each service.
- Create the five role branches from the same commit.

**Gate:** a clean checkout starts, `/checkout` works, and everyone has agreed to the contracts.

## Days 2 and 3: role work

| Role | Day 2: build | Day 3: complete and connect |
|---|---|---|
| 1. Platform and DevOps | Validate the existing demo shop in Docker, including replicas; topology; clear parser errors | User-supplied dependencies, business impact, API service in Docker Compose, image build in CI |
| 2. Benchmark and calibration | Locust runner, Prometheus collection, record validation | Run real benchmarks, calibrate, compare the twin with held-out runs |
| 3. Simulation | Multi-service engine with separate CPU and waiting time | Use calibrated values; failures, spikes and maximum safe traffic |
| 4. ML and AIOps | Bottleneck analysis, ML data pipeline | Fixes and what-if first; then train and evaluate models, anomaly detection |
| 5. API and dashboard | API foundation, dashboard structure, infrastructure page | Connect the remaining pages to the API |

**Day 2 gate:** one benchmark run produces valid records from real measurements.

**Day 3 gate:** simulated and measured p95 are compared on held-out 40-60 RPS runs, even if accuracy misses the target.

## Day 4: everyone
- Merge in role order, 1 to 5, and run the complete workflow.

**Gate:** baseline and one proposed fix can be compared from the dashboard.

## Day 5: everyone
- Run end-to-end tests, validate predictions, fix integration issues, document limits and rehearse the live demo.

**Gate:** a teammate can reproduce the demo from a clean checkout.

## If time runs short

Cut anomaly detection first, then ML prediction, then extra dashboard content. Keep every step of the scenario above.
