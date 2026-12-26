# Benchmarks

Hematite against Siderite commit `2a355e3`, measured on 2026-12-26.

**In short:** Hematite is faster in every workload except `POST /todos` with
every commit flushed to disk, where it is 41 % slower.

These are results from one small virtual machine. Expect the direction to hold
elsewhere, not the exact numbers.

## HTTP

One core for the server, another for `wrk` with 32 keep-alive connections.
Medians of five paired trials of 8 seconds. Every response was 2xx.

| Request | Siderite req/s | Hematite req/s | Change | Server CPU per request |
|---|---|---|---|---|
| `GET /` (text) | 192,661 | 246,820 | +28 % * | 5.2 → 3.8 µs |
| `GET /hello/world` (path) | 150,370 | 254,845 | +69 % * | 6.6 → 3.9 µs |
| `POST /echo` (JSON) | 99,619 | 262,473 | +163 % * | 10.0 → 3.8 µs |
| `GET /todos` (20 rows) | 37,735 | 38,589 | +2 % | 26.4 → 25.9 µs |
| `GET /todos/1` (by key) | 50,251 | 83,403 | +66 % | 19.9 → 12.0 µs |
| `POST /todos` (WAL, `NORMAL`) | 23,586 | 26,731 | +13 % | 37.7 → 32.2 µs |
| `POST /todos` (WAL, `FULL`) | 13,499 | 7,915 | −41 % | 63.6 → 68.9 µs |

\* Hematite reaches about 250,000 req/s on all three rows whatever the work,
which suggests `wrk` was the limit. The real gains may be larger.

| Request | Siderite p99 | Hematite p99 | Siderite peak memory | Hematite peak memory |
|---|---|---|---|---|
| `GET /` | 0.34 ms | 0.16 ms | 7.3 MB | 3.0 MB |
| `POST /echo` | 0.43 ms | 0.14 ms | 7.3 MB | 3.0 MB |
| `GET /todos` | 0.93 ms | 1.14 ms | 11.2 MB | 8.6 MB |
| `GET /todos/1` | 0.72 ms | 0.61 ms | 11.2 MB | 8.5 MB |
| `POST /todos` (`NORMAL`) | 4.64 ms | 5.14 ms | 14.3 MB | 23.5 MB |
| `POST /todos` (`FULL`) | 2.88 ms | 6.04 ms | 13.3 MB | 12.8 MB |

With `synchronous=FULL` both servers sync once per insert and use similar CPU
time. Hematite uses only 55 % of its core, because its event loop waits for
the disk. Siderite writes on another thread and keeps answering meanwhile,
which probably explains the difference.

## In process

The same models, inputs and queries as Siderite's Criterion suites.

| Benchmark | Siderite | Hematite | Ratio |
|---|---|---|---|
| `routing/static` | 695 ns | 88 ns | 7.9× faster |
| `routing/path_param` | 852 ns | 162 ns | 5.3× faster |
| `extract/json_validate_respond` | 2,526 ns | 606 ns | 4.2× faster |
| `validation/parse_value/valid` | 8,793 ns | 2,509 ns | 3.5× faster |
| `validation/parse_json/valid` | 12,509 ns | 4,470 ns | 2.8× faster |
| `validation/parse_value/invalid_20_errors` | 7,806 ns | 3,689 ns | 2.1× faster |
| `orm/queryset_build` | 895 ns | 151 ns | 5.9× faster |
| `orm/compile/sqlite` | 337 ns | 193 ns | 1.7× faster |
| `orm/compile/postgres` | 358 ns | 200 ns | 1.8× faster |
| `orm/sqlite_fetch_100_rows` | 20.0 µs | 17.5 µs | 1.1× faster |
| `orm/get_by_pk` | 1.75 µs | 1.46 µs | 1.2× faster |

## Two ways to reach SQLite

Hematite first used Blood's `sql.sqlite` adapter, and every database workload
was 15 to 52 % slower than in Siderite. The engine under it, `bsqlite`, was not
the reason. These are single statements on a file in WAL mode, one core:

| Statement | C SQLite 3.45.1 | `bsqlite` directly | Through `sql.sqlite` |
|---|---|---|---|
| Select by key | 0.94 µs | 0.91 µs | 9.0 µs |
| Select 20 rows | 2.8 µs | 6.3 to 8.4 µs | 16.8 µs |
| Insert, `RETURNING` | 11 µs | 14 to 15 µs | 23.5 µs |

For every query the adapter reads the column names again, converts each cell
twice and builds an index of the columns. `hematite.sqlite` skips that: it
keeps prepared statements and decodes rows by position.

| HTTP workload | Through `sql.sqlite` | `hematite.sqlite` |
|---|---|---|
| `GET /todos` | 29,200 req/s | 38,589 req/s |
| `GET /todos/1` | 39,360 req/s | 83,403 req/s |
| `POST /todos` (`NORMAL`) | 20,345 req/s | 26,731 req/s |
| `POST /todos` (`FULL`) | 6,533 req/s | 7,915 req/s |

## What to keep in mind

- **Siderite does more.** Its request path includes tokio, a middleware stack,
  dependency injection and hooks that Hematite has not ported. Part of the gap
  is missing features.
- **The in-process requests differ slightly.** Siderite receives a request
  that is already built; Hematite also parses the HTTP bytes. This favours
  Siderite.
- **Different timers.** Criterion reports a mean estimate; `bench/micro`
  reports the median of 50 samples.
- **Overflow checks** stay on in Blood release builds and are off in Rust's.
- **SQLite engines differ:** `bsqlite` 0.0.23 against the C library through
  `rusqlite`. Both used WAL.

## Environment

| | |
|---|---|
| CPU | Intel Xeon, 2 virtual cores |
| System | Linux 6.18, ext4, 8 GB of memory |
| Rust | 1.100.1, release profile, `-C target-cpu=x86-64-v3` |
| Blood | 0.0.23, `blood build`, default CPU `x86-64-v3` |
| Load generator | `wrk` 4.1.0, one thread |

## Run them again

```sh
# In a Siderite checkout
RUSTFLAGS="-C target-cpu=x86-64-v3" \
  cargo build --release -p hello_world -p siderite_todo
RUSTFLAGS="-C target-cpu=x86-64-v3" cargo bench -p siderite-bench \
  --bench validation --bench extract --bench routing --bench orm \
  -- --warm-up-time 1 --measurement-time 2

# Here
mkdir -p build
blood build examples.hello_world.main -o build/hello
blood build bench.todo.main -o build/todo
blood build bench.micro.main -o build/micro
build/micro
python3 bench/http_bench.py --siderite ../siderite/target/release \
  --hematite build --output results.json
```

The HTTP runner needs `wrk`, `taskset` and two cores. It checks that every
answered `POST /todos` left a row in the database. Raw results, every trial
included, are in [`bench/results`](../bench/results).
