# Service dependency map

For the simulator, API and dashboard. It shows which Demo Shop services call each other, where
each fact comes from, and what has to be written down by hand.

## Demo Shop graph

```mermaid
flowchart LR
  customer([Browser]) --> frontend
  locust([Locust]) -. load test .-> checkout
  frontend -->|"/api/products, /api/admin"| catalog
  frontend -->|"/api/checkout, /api/orders"| checkout
  checkout -->|"1. GET /products"| catalog
  checkout -->|"2. POST /authorize"| payment
  checkout -->|"3. save order"| postgres[(postgres)]
  catalog -->|read and manage products| postgres
```

Browser and Locust are traffic sources, not services, so they are not in the topology. Locust
skips the frontend. Payment is a mock: it calls nothing, and the shop makes no external calls.

## What one order does

`POST /checkout` is the request used in the load tests. Checkout makes these calls one after
another and waits for each reply:

| Order | Caller | Target | Operation | Calls |
|---|---|---|---|---|
| 1 | checkout | catalog | `GET /products`, all cart items in one call | 1 |
| 1a | catalog | postgres | read products | 1 |
| 2 | checkout | payment | `POST /authorize` | 1 |
| 3 | checkout | postgres | save the order and its items in one statement | 1 |

- These counts are for a successful order. If a call fails, the later ones are not made. There
  are no retries.
- If step 3 fails, the payment has already been authorised but no order is saved.
- Checkout waits up to 2 s for each HTTP phase (connect, send, receive, free connection), and
  up to 2 s each to get a database connection and run the statement.

All calls are **synchronous**: the request waits for the reply. The code uses `async`/`await`,
so one service copy can handle other requests while it waits.

The other endpoints are in `examples/demo_shop/calls.yaml`. Each makes at most one database call.
Every `/api` request through the frontend becomes one call to Catalog or Checkout.

## Using it from another module

```python
from digital_twin.ingestion.kubernetes import load_kubernetes_manifests
from digital_twin.twin.topology import build_topology, load_call_map

topology = build_topology("demo-shop", load_kubernetes_manifests("examples/demo_shop/k8s"))
call_map = load_call_map("examples/demo_shop/calls.yaml", topology)

for call in call_map.calls_from("checkout", "POST /checkout"):
    print(call.target, call.operation, call.calls_per_request)
```

To follow a request further, use each HTTP call's `target` and `operation` in another
`calls_from`. Calls with `protocol: sql` end at the database.

- `Topology` is the shared contract in `contracts.py`, unchanged.
- `CallMap` and `ServiceCall` are plain validated models. Write a small `calls.yaml` to test
  with, or create the models directly; no manifests are needed for that.
- `calls_per_request: null` means the count is not known. Do not treat it as 1.
- `edges_without_calls(topology, call_map)` lists dependencies nobody has described yet.
- `CallMap` cannot describe calls that run at the same time. The shop has none.

`SystemSimulationRequest` has no field for a `CallMap`. Adding one, and moving these models to
`contracts.py`, is a shared contract change that Role 3 and Role 1 should agree on first.

## Found automatically, and not

| Fact | Source |
|---|---|
| Services, copies, CPU and memory limits | Kubernetes manifests |
| Which service can reach which | Environment variables with an address, such as `CATALOG_URL`, matched to a Kubernetes Service |
| Endpoint, protocol, order, waiting, and number of calls | **Written by hand in `calls.yaml`** |

The parser also cannot see:

- addresses from `envFrom`, `valueFrom`, ConfigMaps or Secrets. It adds a note when it skips one;
- addresses written in code, command arguments or mounted files such as nginx configuration;
- external services. An address that matches no Service in the manifests is ignored without a note;
- whether a configured address is really used. `edges_without_calls` helps to find these.

Left out of `calls.yaml` on purpose:

- `/readyz` on Catalog and Checkout runs `SELECT 1` on the database. Docker Compose calls it
  every 5 seconds, which is very little traffic;
- Prometheus reads `/metrics` from the three Python services;
- the `migrate` container updates the database once at startup. It exists only in Docker Compose.

## Keeping it correct

`tests/twin/test_demo_shop_calls.py` runs every endpoint of the three Python services with fake
connections, and compares the calls made, and their order, with `calls.yaml`. It also checks the
nginx rules, and compares the manifests with Docker Compose. If you add or change a call, update
`calls.yaml`.
