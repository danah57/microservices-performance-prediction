# Team workflow

## Branches and ownership

Each role works on its own branch, created from the same base commit. Open a pull request against `main` and require CI to pass before merging. Avoid committing `.env`, raw benchmark data, trained model binaries, or local dashboard state.

| Role | Branch | Owns | Delivers |
|---|---|---|---|
| 1. Platform and DevOps | `role1/platform-devops` | `src/digital_twin/ingestion/`, `src/digital_twin/twin/`, `src/digital_twin/analysis/business_impact.py`, `examples/demo_shop/`, `deploy/`, Docker files, `.github/`, `Makefile`, `scripts/` | System configuration, topology and a stable test environment |
| 2. Benchmark and calibration | `role2/benchmark-calibration` | `src/digital_twin/benchmarking/`, `src/digital_twin/performance/` | Valid benchmark records and calibrated service values |
| 3. Simulation | `role3/simulation` | `src/digital_twin/simulation/` | Multi-service predictions and maximum safe traffic |
| 4. ML and AIOps | `role4/ml-aiops` | `src/digital_twin/analysis/` except `business_impact.py`, `src/digital_twin/recommendations/` | Predictions, anomalies, bottlenecks and fixes |
| 5. API and dashboard | `role5/api-dashboard` | `src/digital_twin/api/`, `dashboard/`, `tests/integration/` | The complete workflow in the browser |

Each role also owns its tests, in `tests/<module>/`. Ask the owner before changing their files.

## Changing shared contracts

`src/digital_twin/contracts.py` is shared by everyone. Change it in its own small pull request, prepared by Role 1 and reviewed by every role that uses the changed model. Merge it before the code that depends on it, then tell the team to update their branches.

Modules exchange contract models and do not import each other's internal helpers. The agreed entry points are in `docs/contracts.md`.

## Definition of done

A task is done when code is committed, tests cover the expected behavior, docs/config are updated, and the change can be reproduced from a clean checkout. Record failed experiments; never remove a failed validation result simply because it misses a target.

## Dataset hygiene

- Keep `run_id`, scenario, load multiplier, repeat, and UTC timestamp on every row.
- Keep 4x/5x validation workloads out of training and feature selection.
- Reject a benchmark run when achieved load is more than 5% below target, or document why it is retained.
- Keep raw logs separate from normalized dataset output; preserve the raw run metadata.
