# Five-day MVP plan

Roles and file ownership are in `CONTRIBUTING.md`. Module interfaces are in `docs/contracts.md`.

## Day 1: shared base
- Review and merge the contracts, demo shop changes and role ownership.
- Start the full stack in Docker and confirm that Prometheus reports CPU and memory for each service.
- Create the five role branches from the same commit.

**Gate:** a clean checkout starts, `/checkout` works, and everyone has agreed to the contracts.

## Day 2: main functionality
- Role 1: parser error messages, topology.
- Role 2: benchmark runner, Prometheus collection, validation.
- Role 3: multi-service flow with separate CPU and waiting time.
- Role 4: bottleneck rules, ML data pipeline.
- Role 5: API for upload and topology, first dashboard page.

**Gate:** one benchmark run produces valid records from real measurements.

## Day 3: calibration and prediction
- Role 1: business impact, API service in Docker Compose, image build in CI.
- Role 2: calibration from 1x-3x traffic, then the full benchmark.
- Role 3: failures, spikes, timeouts, maximum safe traffic.
- Role 4: train and evaluate models, anomalies, fixes, what-if.
- Role 5: remaining endpoints and pages.

**Gate:** predicted and measured results are compared on held-out 4x-5x runs, even if accuracy misses the targets.

## Day 4: integration
- Merge in role order, 1 to 5, and run the complete workflow.

**Gate:** baseline and one proposed fix can be compared from the dashboard.

## Day 5: proof and demo
- Fix integration bugs, publish accuracy results, document limits and rehearse the demo.

**Gate:** a teammate can reproduce the demo from a clean checkout.

## If time runs short

Keep upload, benchmark, calibration, simulation, bottleneck and what-if. Cut anomaly detection first, then extra dashboard content.
