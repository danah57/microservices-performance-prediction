# InfraTwin AI: Calibrated Digital Twin for Online Services

Tests infrastructure before it reaches production. The platform reads a system's configuration, combines it with benchmark measurements to build a digital twin, simulates load and failures, and recommends improvements. A small synthetic shop in `examples/demo_shop/` is the first system under test.

## Platform modules

| Module | Location | Status |
|---|---|---|
| 1. Infrastructure ingestion | `src/digital_twin/ingestion/` | Kubernetes and Compose with optional Dockerfile and environment metadata |
| 2. Digital twin generator | `src/digital_twin/twin/` | Works, using default performance profiles |
| 3A. Benchmarking | `src/digital_twin/benchmarking/` | CSV writer only; collecting results is planned |
| 3B. Performance modeling | `src/digital_twin/performance/` | Placeholder profiles; calibration planned |
| 4. Simulation engine | `src/digital_twin/simulation/` | One service at a time; dependencies and failures planned |
| 5. Bottleneck analysis and business impact | `src/digital_twin/analysis/` | Planned |
| 6. Recommendations and what-if | `src/digital_twin/recommendations/` | Planned |
| 7. Dashboard | `dashboard/` | Multi-page Streamlit UI; infrastructure import and JSON export work, other views use illustrative demo data |
| API | `src/digital_twin/api/` | Planned |

### Parse infrastructure into JSON

Open [Import infrastructure](http://localhost:8501) and select **Infrastructure files**.
Upload Kubernetes YAML or Compose, optionally with Dockerfiles, environment references
and client profiles. Download the inventory as `infrastructure.json`. A Dockerfile alone
produces metadata and an invalid deployment report.

```bash
python -m digital_twin.ingestion.parser_service examples/infrastructure/input --name example --output infrastructure.json
```

See the [parser guide](docs/infrastructure-parser.md), [sample JSON](examples/infrastructure/normalized.json)
and [JSON Schema](docs/infrastructure.schema.json). Quantitative performance remains
unknown without client profiles. No uploaded code runs.

### Legacy twin configuration

The separate legacy command below adds assumed performance values. Its Dockerfile
mode produces a single-service estimate and does not validate deployment readiness.

From the project root after `pip install -e .`:

```bash
python scripts/build_twin.py Dockerfile --target shop --name demo-shop --rps 10 --show-steps
python scripts/build_twin.py examples/demo_shop/k8s --name demo-shop --rps 10 --show-steps
```

`--show-steps` prints the parser result to stderr and the twin to stdout. With
`--output system.yaml`, the file contains only the validated twin and both steps
appear on stderr. The default CLI output remains a reusable YAML document.

The CLI detects Dockerfile, Dockerfile.* and *.dockerfile filenames. For another
name use `--format dockerfile`. The last build stage is selected unless you specify
`--target`. Use `--service checkout` to override the stage name or the fallback
`app`. The parser follows named FROM stages, records the base image, literal EXPOSE
ports and CMD/ENTRYPOINT presence, and skips command arguments and ENV values.
It does not expand variables, inspect image contents, or support heredocs and
backtick continuations. Docker Compose files are a separate format.

A Dockerfile describes a build. It cannot establish the deployed service graph.
For this input, one replica, 1000 millicores and 512 MB are defaults. Empty
dependencies mean unknown. Use deployment manifests for configured resources
and dependency evidence. Benchmark the service before relying on service times.

### Build a twin from Kubernetes manifests

After `pip install -e .`:

```bash
python scripts/build_twin.py examples/demo_shop/k8s --name demo-shop --rps 10
```

Add `--profile catalog=medium_crud` to choose a performance profile, or `--output system.yaml` to save the result. Manifests do not say how fast an application is, so generated service times are placeholders marked `default_profile` with `low` confidence. Values the parser could not determine are printed as notes.


## Demo environment

```text
Browser -> Frontend (nginx) -> Catalog  -> PostgreSQL (products)
                            -> Checkout -> Catalog
                                        -> Mock Payment
                                        -> PostgreSQL (orders)
Locust  -> Checkout

FastAPI /metrics -> Prometheus -> Grafana
                    |
Kubernetes YAML -> ingestion -> twin generator -> system YAML -> simulator
(planned: benchmarks -> calibration -> twin -> analysis -> dashboard)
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
python scripts/setup_env.py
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
| Demo shop | http://localhost:8080 |
| Catalog API docs | http://localhost:8001/docs |
| Checkout API docs | http://localhost:8002/docs |
| Mock Payment API docs | http://localhost:8003/docs |
| InfraTwin dashboard | http://localhost:8501 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 |
| PostgreSQL | `localhost:5432` |

Local Grafana credentials in this scaffold are `admin` / `local-admin-change-me`. Keep the ports bound to localhost and change the password if the environment is shared.

In Grafana, open **Dashboards > Demo shop load test** to watch traffic, response time, errors and CPU for each service during a load test. To change the charts, edit `deploy/grafana/provisioning/dashboards/demo-shop.json`.

### 6. Verify the service flow

```bash
curl http://localhost:8001/healthz
curl http://localhost:8002/healthz
curl http://localhost:8003/healthz
curl -X POST http://localhost:8002/checkout \
  -H 'Content-Type: application/json' \
  -d '{"items": [{"product_id": 1, "quantity": 2}], "customer": {"name": "Test", "email": "test@example.com", "address": "1 Test Street", "city": "Cairo"}}'
python scripts/smoke_test.py
PYTHONPATH=src python scripts/validate_config.py
```

The shop has product, cart, checkout, order confirmation, order history and admin pages. The cart and the list of your own orders are kept in the browser; orders are stored in PostgreSQL. There are no user accounts, stock levels or real payments.

The smoke test places an order through the web page's API and checks that it was saved in PostgreSQL.

The `migrate` service applies any new file from `examples/demo_shop/database/migrations/` each time the stack starts. To change the database, add a new numbered file; do not edit one that has already been applied.

#### Managing products

`python scripts/setup_env.py` creates `.env` with a random admin password. Start the stack, open http://localhost:8080/admin.html and sign in with the `ADMIN_PASSWORD` value from `.env`. You can add, edit and remove products, and upload JPEG, PNG or WebP photos of up to 5 MB.

Keep products 1 and 5: the load test and smoke test order them.

The shop is built with production practices, but it is still a test system. Before real customers could use it, it would need HTTPS, a real payment provider, customer accounts, stock control and database backups.

### 7. Start Locust when you are ready to measure

```bash
docker compose --profile loadtest up --build -d locust
```

Open http://localhost:8089. Start with low traffic on a laptop. There are two ways to run a test:

- **Fixed speed (use this for calibration):** open the custom parameters in the start form and set **Target RPS**, for example 10. Use 100 users and a ramp-up of 50. The users share the target rate and send orders at random times.
- **Fixed number of users:** leave Target RPS at 0. Each user waits 0.1–0.5 seconds between orders.

Run each speed for at least 5 minutes. Always compare the measured RPS with the target: if it is lower, the shop could not keep up. This setup does not yet produce the complete benchmark dataset described in the contracts.

To test several replicas of a service, use the scaling override, which removes the fixed host ports (Docker Compose 2.24.4 or newer):

```bash
docker compose -f docker-compose.yml -f docker-compose.scale.yml up -d --scale payment=2
```

Each container runs one Uvicorn worker, because Prometheus would otherwise see only one worker's metrics. Scale with replicas instead. Checkout keeps connections open, so traffic may not be spread perfectly evenly between replicas.

The `*_CPU_MS` settings in `.env` control how much CPU each request uses. This work is synthetic: it exists so the services can reach their limits on a laptop.

### 8. Run Python checks locally (optional)

Use a Python 3.12 environment inside WSL:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev,ml,dashboard,load,demo]'
pytest
ruff check src examples dashboard scripts tests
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
src/digital_twin/          The platform (* = planned, description only)
  contracts.py             Shared Pydantic interfaces between modules
  ingestion/               kubernetes.py, system_yaml.py
  twin/                    generator.py, topology.py
  benchmarking/            dataset.py, runner.py*, prometheus.py*, validation.py*
  performance/             profiles.py, calibration.py*, accuracy.py*
  simulation/              service_queue.py, scenarios.py*, multi_service.py*, capacity.py*
  analysis/                bottlenecks.py*, business_impact.py*
    ml/                    dataset.py*, preprocessing.py*, performance_predictor.py*,
                           anomaly_detector.py*, evaluation.py*, model_manager.py*
  recommendations/         fixes.py*, what_if.py*
  api/                     main.py*, storage.py*
    routes/                infrastructure.py*, twins.py*, benchmarks.py*, simulations.py*,
                           analysis.py*, recommendations.py*
dashboard/                 app.py, api_client.py*
  assets/                  Streamlit dashboard stylesheet
  components/              Shared dashboard UI and stylesheet loader
  views/                   overview.py, infrastructure.py, benchmark_twin.py,
                           simulation.py, analysis_fixes.py, business_impact.py
examples/demo_shop/        Example client system
  frontend/                Shop web pages served by nginx
  catalog/ checkout/ payment/   FastAPI services
  database/                PostgreSQL connection code and migrations
  service_api.py           Their shared health checks and metrics
  system.yaml              System and experiment configuration
  calls.yaml               Calls each request makes between services
  k8s/                     Sample manifests for the parser
  locustfile.py            Checkout load test
deploy/                    Prometheus and Grafana configuration
scripts/                   setup_env, build_twin, validate_config, smoke_test
tests/                     Automated tests, grouped by module
docs/                      Workflow, contracts, topology and five-day plan
```

## Working rules for the first five days

1. Agree on contracts before changing them. `docs/contracts.md` is the shared reference.
2. Start with checkout-only calibration and validation before claiming whole-shop accuracy.
3. Keep 1x–3x training data separate from 4x–6x validation data.
4. Record misses, reject runs with achieved load more than 5% below target unless justified, and keep machine/configuration metadata with every run.
5. Use measured evidence for root causes and money estimates. Treat financial figures as editable estimates with visible assumptions, never promises.
6. Read `CONTRIBUTING.md` and `docs/five-day-plan.md` before splitting work.

## Proposal targets to evaluate, not assume

- First service to fail correct in at least 4/5 scenarios.
- Breaking load predicted within 20% of measured load.
- p95 latency predicted within 30% of measured p95.
- Ranking of the three candidate fixes matches measured results.

These targets are not claims about this scaffold. They become acceptance criteria only after the measurement and validation harness is implemented.
