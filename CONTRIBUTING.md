# Team workflow

## Branches and ownership

Use one short-lived branch per task, for example `feat/checkout-flow` or `feat/simulator-contract`. Open a pull request against `main`; require CI to pass before merging. Avoid committing `.env`, raw benchmark data, trained model binaries, or local dashboard state.

| Member | Primary ownership | Main handoff |
|---|---|---|
| 1 — Platform | `examples/demo_shop/`, `src/digital_twin/ingestion/`, `src/digital_twin/twin/`, `Dockerfile`, `docker-compose.yml` | Stable service behavior and config switches |
| 2 — Measurement | `examples/demo_shop/locustfile.py`, `deploy/`, `src/digital_twin/benchmarking/` | Clean benchmark rows and measurement metadata |
| 3 — ML/simulation | `src/digital_twin/simulation/`, `src/digital_twin/performance/` | Predictions and evaluation outputs |
| 4 — Diagnosis | `src/digital_twin/analysis/`, `src/digital_twin/recommendations/`, `src/digital_twin/contracts.py` with review | Evidence-backed root causes and ranked candidate fixes |
| 5 — Integration/MLOps | `dashboard/`, `scripts/`, `.github/`, integration tests/docs | Reproducible, integrated demo |

The simulator owner is Member 3, with Member 1 supporting service behavior and Member 2 supporting measurement validity. Contract changes require a quick review from the producers and consumers of that contract.

## Definition of done

A task is done when code is committed, tests cover the expected behavior, docs/config are updated, and the change can be reproduced from a clean checkout. Record failed experiments; never remove a failed validation result simply because it misses a target.

## Dataset hygiene

- Keep `run_id`, scenario, load multiplier, repeat, and UTC timestamp on every row.
- Keep 4x/5x validation workloads out of training and feature selection.
- Reject a benchmark run when achieved load is more than 5% below target, or document why it is retained.
- Keep raw logs separate from normalized dataset output; preserve the raw run metadata.
