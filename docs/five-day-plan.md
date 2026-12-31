# Five-day MVP plan

## Day 1 — Foundations
- All members: agree on config, dataset columns, thresholds, contracts, and ownership.
- Member 1: build/run three mock services and PostgreSQL using Compose.
- Member 2: verify service metrics and a first Locust run.
- Member 3: validate the config and run the single-service simulation contract.
- Member 4: define anomaly evidence and fix-recommendation contract.
- Member 5: enable CI, tests, and an initial dashboard shell.

**Gate:** clean checkout can start the app; `/checkout` works; config validates; shared contracts are merged.

## Day 2 — Measure
- Generate baseline runs and check achieved traffic, latency, errors, and resource metrics.
- Freeze the dataset schema and write a clean run-table output.
- Extend the simulator with measured service times and timeout assumptions.

**Gate:** one valid end-to-end benchmark row per service/scenario/repeat is produced reproducibly.

## Day 3 — Checkout proof
- Train calibration baselines using only 1x–3x data.
- Validate against held-out 4x/5x runs.
- Record errors and decide whether to expand or reduce scope.

**Gate:** predicted-vs-observed report exists, even if accuracy misses the targets.

## Day 4 — Whole-shop slice
- Add the remaining services to simulation, the five proposal scenarios, an evidence-based diagnosis, and a dashboard scenario comparison.

**Gate:** at least baseline plus one candidate fix can be run and compared end-to-end.

## Day 5 — Proof and demo
- Run integration/regression tests, compute accuracy metrics, document limits, make setup reproducible, and prepare the live demo.

**Gate:** a teammate can reproduce the main experiment from a clean checkout. The 105-run matrix is attempted only if the core test is stable and test time remains.
