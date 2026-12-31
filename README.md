# Calibrated Digital Twin for Online Services

A five-day research MVP that measures a small synthetic e-commerce system, calibrates per-request service costs, simulates overload, validates predictions against held-out load tests, and explains candidate fixes.

> **Starter scaffold notice:** this repository contains the initial environment, three minimal APIs, shared contracts, and a first single-service queue simulator. It is not yet the complete proposal implementation. In particular, order persistence, full benchmark automation, ML calibration, multi-service queue propagation, diagnosis, and dashboard comparisons remain team tasks. The payment endpoint is mock-only; no real payments or customer data are used.

## Architecture

```text
Locust -> Checkout -> Catalog
                 \-> Mock Payment
PostgreSQL (provisioned; persistence integration is a team task)

FastAPI /metrics -> Prometheus -> Grafana
                    |
System YAML -> shared contracts -> calibration -> queue simulator
                                          |               |
                                          +---- dashboard-+
```

## Windows + WSL2 + Docker Desktop setup

### 1. Check prerequisites on Windows

In PowerShell:

```powershell
wsl --version
wsl -l -v
docker --version
docker compose version
```

Use a WSL 2 distribution (Ubuntu is fine). Docker Desktop should use the WSL 2 engine, and integration should be enabled for that distribution under **Settings → Resources → WSL Integration**. If Docker was installed directly inside Ubuntu previously, avoid running a second independent Docker Engine alongside Docker Desktop.

### 2. Keep the code inside the Linux filesystem

Open Ubuntu/your WSL distribution and create a working folder under your Linux home directory. This is preferable to `/mnt/c/...` for typical Linux-container development performance.

```bash
mkdir -p ~/projects/digital-twin
cd ~/projects/digital-twin
```

Extract this starter archive into that folder. Keep source code under the WSL filesystem and open it with VS Code's WSL extension if you use VS Code.

### 3. Create the GitHub repository

On GitHub, create a **new empty repository** (do not pre-create a README, license, or `.gitignore`, since this starter already has them). In WSL, from the project root:

```bash
git init
git branch -M main
git add .
git commit -m "chore: initialize calibrated digital twin MVP"
git remote add origin https://github.com/<YOUR-ORG-OR-USER>/<YOUR-REPO>.git
git push -u origin main
```

Replace the remote URL with the repository you created. Invite the other four members and agree on branch ownership in `CONTRIBUTING.md`.

### 4. Add local environment values

```bash
cp .env.example .env
```

Edit `.env` only for local values. Do not commit it. The sample credentials are development-only and must not be used for a remotely exposed environment.

### 5. Build and start the default stack

Make sure Docker Desktop is running, then from the project root in WSL:

```bash
docker compose config
docker compose up --build -d
docker compose ps
```

Open these local URLs:

| Component | URL |
|---|---|
| Catalog API docs | http://localhost:8001/docs |
| Checkout API docs | http://localhost:8002/docs |
| Mock Payment API docs | http://localhost:8003/docs |
| Dashboard shell | http://localhost:8501 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 |
| PostgreSQL | `localhost:5432` |

Local Grafana credentials in this scaffold are `admin` / `local-admin-change-me`. Keep the ports bound to localhost and change the password if the environment is shared.

### 6. Verify the service flow

```bash
curl http://localhost:8001/healthz
curl http://localhost:8002/healthz
curl http://localhost:8003/healthz
curl -X POST http://localhost:8002/checkout \
  -H 'Content-Type: application/json' \
  -d '{"product_id": 1, "quantity": 1}'
PYTHONPATH=src python scripts/validate_config.py
```

The checkout response contains `persistence: not_implemented_in_scaffold`; that is an explicit reminder that PostgreSQL is provisioned but order persistence still needs implementation.

### 7. Start Locust when you are ready to measure

```bash
docker compose --profile loadtest up --build -d locust
```

Open http://localhost:8089. Start with a very low user count on a laptop. The initial Locust file is a smoke/load-test starting point, not a calibrated benchmark harness. It does not yet emit the proposal's complete normalized dataset.

### 8. Run Python checks locally (optional)

Use a Python 3.12 environment inside WSL:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev,ml,dashboard,load]'
pytest
ruff check src apps tests loadtests
```

Alternatively, rely on the GitHub Actions workflow for the initial CI checks. The Docker image does not install development-only test tools.

## Useful Compose commands

```bash
docker compose logs -f --tail=100
docker compose logs -f checkout
docker compose ps
docker compose down                 # stop containers, keep named data volumes
docker compose down -v              # destructive: also deletes Postgres/Prometheus/Grafana data
```

## Repository layout

```text
apps/
  catalog/main.py        Catalog mock API
  checkout/main.py       Checkout orchestration endpoint
  payment/main.py        Mock-only payment endpoint
  dashboard.py           Streamlit dashboard shell
configs/
  system.yaml            System-of-record experiment configuration
  prometheus.yml         Metrics scrape configuration
grafana/provisioning/    Prometheus datasource provisioning
loadtests/locustfile.py  Initial checkout load test
scripts/                 Smoke-test and configuration validation helpers
src/digital_twin/
  contracts.py            Shared Pydantic interfaces
  config.py               YAML loading and validation
  dataset.py              Validated benchmark CSV writer
  simulator.py            First service-level SimPy model
  service_api.py          Common health endpoints and HTTP metrics
tests/                    Contract, config, and simulator tests
docs/                     Interface and five-day plan
```

## Working rules for the first five days

1. Agree on contracts before changing them. `docs/contracts.md` is the shared reference.
2. Start with checkout-only calibration and validation before claiming whole-shop accuracy.
3. Keep 1x–3x training data separate from 4x/5x validation data.
4. Record misses, reject runs with achieved load more than 5% below target unless justified, and keep machine/configuration metadata with every run.
5. Use measured evidence for root causes and money estimates. Treat financial figures as editable estimates with visible assumptions, never promises.
6. Read `CONTRIBUTING.md` and `docs/five-day-plan.md` before splitting work.

## Proposal targets to evaluate, not assume

- First service to fail correct in at least 4/5 scenarios.
- Breaking load predicted within 20% of measured load.
- p95 latency predicted within 30% of measured p95.
- Ranking of the three candidate fixes matches measured results.

These targets are not claims about this scaffold. They become acceptance criteria only after the measurement and validation harness is implemented.
