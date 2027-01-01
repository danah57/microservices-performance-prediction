# Demo shop load-test results

First measured runs of the demo shop, 2027-01-01. Use them to calibrate the twin
and to check the simulator. All values here are **measured**, not simulated,
except where a line says "estimate".

## Main findings

- Checkout CPU is the bottleneck. Catalog and Payment had spare CPU in every run.
- **The laptop's power source changes the results.** On battery each order needs about
  20–60% more CPU time than on the charger. Never mix battery and charger runs.
- With customers arriving at random, one Checkout copy meets the p95 limit of 500 ms
  at 10 requests per second (RPS) in both power states. On battery it misses at 20. On
  the charger it misses at 40; 20 and 30 still need a full run.
- With a fixed number of users, one copy peaked at about 45–50 RPS. That is its
  maximum speed, not a safe speed.
- At 50 users, two copies miss the limit (p95 760 ms). Three copies are
  borderline (p95 520 ms for the full run).
- Two copies gave about 1.7 times the throughput of one, not 2 times.
- Pushed past its maximum, one copy served 47–48 RPS with a p95 of 3.6–3.9 s.

## Which runs used battery and which used the charger

From the Windows power log. CPU per order is Checkout CPU time divided by orders.

| Run | Start (UTC) | Power | Checkout CPU per order | p95 ms |
|---|---|---|---|---|
| 10 RPS, first set | 19:34:36 | Battery | 26.5 ms | 220 |
| 20 RPS, first set | 19:40:40 | Battery | 25.9 ms | 630 |
| 30 RPS, first set | 19:48:30 | Battery | 24.0 ms | 1,400 |
| 40 RPS, third set | 21:26:48 | Battery | 20.6 ms | 1,800 |
| 10 RPS, third set | 21:10:34 | Charger | 16.7 ms | 85 |
| 20 RPS, third set | 21:20:01 | **Changed during the run** | 16.2, then 24.8 ms | 290 (mixed) |
| 40 RPS, second set | 20:22:29 | Charger | 17.1 ms | 630 |
| 50 RPS, second set | 20:28:38 | Charger | 20.0 ms | 3,600 |
| 60 RPS, second set | 20:34:17 | Charger | 19.5 ms | 3,900 |

- The charger was disconnected at 21:23:06, during the third-set 20 RPS run. Checkout CPU
  per order rose from about 16 to 25 ms within 30 seconds, at the same traffic. This is the
  clearest evidence that power source is the cause.
- Before the change, p95 in the 5-second history was 86–520 ms, with 1 of 32 points over
  500 ms. After it, p95 was 200–1,000 ms, with 8 of 22 points over.
- **Still missing:** full 20 and 30 RPS runs on the charger.
- All the fixed-user runs below were on the charger.

## Fixed-speed runs: 10, 20 and 30 RPS (first set, on battery)

One Checkout copy, 100 users, orders sent at random times, about five minutes per run,
no failures. Response times are from Locust for the full run. CPU is from Prometheus,
without the first 40 seconds.

| | 10 RPS | 20 RPS | 30 RPS |
|---|---|---|---|
| Start (UTC) | 19:34:36 | 19:40:40 | 19:48:30 |
| Measured RPS | 10.1 | 20.2 | 29.9 |
| Requests | 3,023 | 6,042 | 8,968 |
| Average ms | 124 | 192 | 380 |
| Median ms | 100 | 130 | 200 |
| p95 ms | 220 | 630 | 1,400 |
| p99 ms | 280 | 1,100 | 1,900 |
| p95 limit of 500 ms | Pass | Miss | Miss |
| History points with p95 over 500 ms* | 0 of 54 | 24 of 54 | 47 of 55 |
| Checkout CPU | 26% | 52% | 72% |
| Catalog CPU | 10% | 19% | 25% |
| Payment CPU | 9% | 18% | 23% |
| Checkout CPU per order | 26.5 ms | 25.9 ms | 24.0 ms |
| Catalog average ms (inside the service) | 9 | 11 | 12 |
| Payment average ms (inside the service) | 33 | 37 | 40 |

\* From the 5-second report history, without the first five points at 100 users.

- Almost all the extra time is added in Checkout, including its database write. Catalog and Payment hardly slow down.
- At 20 RPS the slow periods come and go: p95 moves between 220 and 1,100 ms while
  Checkout CPU averages only 52%. The cause is not proved. One possible cause is the
  1 CPU limit pausing Checkout during short bursts. Docker's counters show such pauses,
  but they cover the container's whole life, not these runs alone.
- A simulator that uses only average CPU time may therefore predict p95 values that are
  too low. Compare p95 as well as the average.
- CPU per order is higher here than in the fixed-user runs (17.9 ms at 30 users), because
  these runs were on battery and those were on the charger.

## Fixed-speed runs: 40, 50 and 60 RPS (second set, on the charger)

Same setup, about 30 minutes after the first set.

| | 40 RPS | 50 RPS | 60 RPS |
|---|---|---|---|
| Start (UTC) | 20:22:29 | 20:28:38 | 20:34:17 |
| Measured RPS | 40.1 | 46.7 | 48.1 |
| Requests | 12,035 | 14,001 | 14,414 |
| Failures | 0 | 0 | 8 (0.06%) |
| Average ms | 199 | 1,815 | 2,008 |
| Median ms | 110 | 1,600 | 1,800 |
| p95 ms | 630 | 3,600 | 3,900 |
| p99 ms | 1,200 | 4,900 | 5,200 |
| p95 limit of 500 ms | Miss | Miss | Miss |
| History points with p95 over 500 ms | 29 of 55 | 55 of 55 | 55 of 55 |
| Checkout CPU | 69% | 94% | 95% |
| Catalog CPU | 27% | 32% | 32% |
| Payment CPU | 27% | 31% | 31% |
| Checkout CPU per order | 17.1 ms | 20.0 ms | 19.5 ms |

- 40 RPS had a lower p95 here than 30 RPS in the first set (630 against 1,400 ms). The
  first set was on battery.
- **50 and 60 RPS were not reached.** All 100 users were mostly waiting for replies, so
  Locust could not send faster. Both runs show one copy at its maximum, with about 85–95
  orders in progress on average. Simulate them with the 100-user cap, not as open 50 and 60 RPS traffic.
- The 8 failures were HTTP 503 from Checkout's database step. Payment had already been
  authorised, so these are payments without a saved order.

## Fixed-speed runs: 10, 20 and 40 RPS (third set)

Same setup, no failures. Check the power column before comparing.

| | 10 RPS | 20 RPS | 40 RPS |
|---|---|---|---|
| Start (UTC) | 21:10:34 | 21:20:01 | 21:26:48 |
| Power | Charger | Charger, then battery | Battery |
| Measured RPS | 10.1 | 20.2 | 40.0 |
| Requests | 3,015 | 6,064 | 12,002 |
| Average ms | 65 | 112 | 639 |
| Median ms | 60 | 75 | 460 |
| p95 ms | 85 | 290 | 1,800 |
| p99 ms | 100 | 660 | 2,700 |
| p95 limit of 500 ms | Pass | Do not use | Miss |
| History points with p95 over 500 ms | 0 of 55 | 9 of 55 | 52 of 54 |
| Checkout CPU | 17% | 41% | 84% |
| Catalog CPU | 7% | 16% | 29% |
| Payment CPU | 7% | 15% | 28% |

## Test setup

| Setting | Value |
|---|---|
| Request | `POST /checkout`: one Catalog call, one Payment call, one database write |
| Load tool | Locust, sending directly to `http://checkout:8002` |
| User wait between requests | Fixed-user runs: random, 0.1–0.5 s. Fixed-speed runs: set by Target RPS |
| Limits per container | 1 CPU, 512 MB |
| Configured CPU work | Checkout 10 ms, Catalog 5 ms, Payment 5 ms |
| Configured Payment delay | 25 ms |
| Database pool | Checkout 5, Catalog 10 |
| HTTP and database timeouts | 2 s |
| Catalog and Payment copies | 1 each |
| Machine | One Windows PC running Docker Desktop, 6 CPUs, shared by all containers and Locust |

Breaking point: p95 above 500 ms, or error rate above 1%.

## Fixed-user runs: response times and throughput

Start times are UTC. RPS is the average under load, not Locust's "Current RPS",
which only shows the speed when the test stopped. "–" means not recorded.

| Start | Checkout copies | Users | RPS | Average ms | Median ms | p95 ms | p99 ms | Requests | Failures |
|---|---|---|---|---|---|---|---|---|---|
| 18:25:02 | 1 | 5 | 13.6 | 74 | – | 89 | – | 889 | 0 |
| 18:40:21 | 1 | 20 | 43.5 | 166 | 130 | 430 | 610 | 7,082 | 0 |
| 18:43:34 | 1 | 30 | ~48 | 331 | 300 | 710 | 930 | 9,427 | 0 |
| 18:28:38 | 1 | 50 | ~46 | 762* | – | ~2,200* | – | – | – |
| 18:29:37 | 1 | Ramp toward 1,000 | 24–38 | 5,000–28,000* | – | >5,000* | – | 11,547 | 3,783 (33%) |
| 18:52:57 | 2 | 50 | ~78 | 328 | 280 | 760 | 1,000 | 9,189 | 0 |
| 19:08:38 | 3 | 50 | ~96 | 219 | 180 | 520 | 710 | 11,096 | 0 |

\* Measured inside Checkout by Prometheus. The other response times come from
Locust. The two sources measure at different points, so do not mix them in one
calibration. The largest Prometheus bucket is 5 s, so higher p95 values are unknown.

## Fixed-user runs: CPU use

Percent of one CPU, from Prometheus. Each container is limited to 100%.

| Checkout copies | Users | Checkout | Catalog | Payment |
|---|---|---|---|---|
| 1 | 5 | ~23% | ~9% | ~9% |
| 1 | 20 | ~76% | ~30% | ~29% |
| 1 | 30 | ~87% | ~33% | ~32% |
| 1 | 50 | 93% | 31% | 31% |
| 1 | Ramp toward 1,000 | ~96% | ~25% | ~25% |
| 2 | 50 | ~166% total (~83% each) | ~55% | ~54% |
| 3 | 50 | ~182% total (41%, 74%, 68%) | ~67% | ~65% |

Checkout CPU per order was 17.9 ms (1 copy, 30 users), ~21.3 ms (2 copies) and
~19 ms (3 copies). The cause of the difference is unknown. These values are higher
than the configured 10 ms because they include the rest of the request handling.

## How the 50-user runs changed over time

From the 5-second history in the saved Locust reports, without the first 35 seconds:

| | 2 copies | 3 copies |
|---|---|---|
| RPS | 65–86, slower in the second half | 93–101 |
| p95 | 520–1,000 ms | 420–540 ms |
| History points with p95 over 500 ms | 18 of 18 | 9 of 17 |

- **2 copies:** RPS averaged about 83 in the first half and 74 in the second. The
  cause is unknown.
- **3 copies:** p95 was 620–770 ms for about the first 25 seconds at 50 users, then settled
  around 490 ms. The start of the run pushes the full-run p95 up to 520 ms.

## Overload run

The errors were HTTP 503 and 502. About 1,900 payments were approved without an
order being saved, because Checkout authorises the payment before it writes the
order. The likely cause is the database pool of 5 with a 2 s timeout.

## Limits of this data

- Most setups were run once. Fixed-speed runs lasted five minutes. Fixed-user runs lasted
  about one to three and a half minutes, and the one-copy, 50-user run about 50 seconds.
- Everything shared one PC, so another machine will give different numbers.
- With three copies the load was uneven (about 22, 38 and 36 RPS). A likely reason,
  not proved, is that each Locust user keeps its connection to one copy.
- The fixed-speed sets mix battery and charger runs (see above).
- In the fixed-user runs, users wait for a reply before ordering again, which slows the
  traffic when the shop is slow. Customers arriving at random do not, so the safe speed is lower
  than those runs suggest.

## Before using these runs

- **Power:** keep the charger connected for every new run, and check it stays connected.
- **Calibration:** use 10, 20 and 30 RPS on the charger. The 20 and 30 runs are still
  missing. Until then, the battery runs are good enough for building and trying the code.
- Leave the third-set 20 RPS run out, because its power source changed.
- **Validation:** use the second-set 40, 50 and 60 RPS runs (charger), and do not tune on them.
- **Fixed-user runs:** use them only as a rough cross-check. Skip the first 35 seconds.
- **Overload run:** leave it out of calibration.
- Checkout's idle connection limit was raised from 5 to 75 seconds after the
  fixed-user runs and before the fixed-speed runs.
