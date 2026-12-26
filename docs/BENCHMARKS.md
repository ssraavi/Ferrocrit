# Benchmarks

Hematite against Siderite commit `2a355e3`, measured on 2026-12-26.

**In short:** routing, extraction and validation are 2 to 8 times faster than
in Siderite. Everything that reaches SQLite is slower, by 15 to 52 %, because
Blood's own SQLite engine is slower than the C library Siderite uses.

These are results from one small virtual machine. Expect the direction to hold
elsewhere, not the exact numbers.

## HTTP

One core for the server, another for `wrk` with 32 keep-alive connections.
Medians of five paired trials of 8 seconds. Every response was 2xx.

| Request | Siderite req/s | Hematite req/s | Change | Server CPU per request |
|---|---|---|---|---|
| `GET /` (text) | 203,456 | 256,120 | +26 % * | 4.9 → 3.7 µs |
| `GET /hello/world` (path) | 146,110 | 263,956 | +81 % * | 6.8 → 3.7 µs |
| `POST /echo` (JSON) | 103,139 | 266,032 | +158 % * | 9.7 → 3.7 µs |
| `GET /todos` (20 rows) | 37,978 | 29,200 | −23 % | 26.3 → 34.2 µs |
| `GET /todos/1` (by key) | 49,282 | 39,360 | −20 % | 20.2 → 25.4 µs |
| `POST /todos` (WAL, `NORMAL`) | 23,986 | 20,345 | −15 % | 37.1 → 43.4 µs |
| `POST /todos` (WAL, `FULL`) | 13,699 | 6,533 | −52 % | 64.0 → 85.8 µs |

\* Hematite reaches about 260,000 req/s on all three rows whatever the work,
which suggests `wrk` was the limit. The real gains may be larger.

| Request | Siderite p99 | Hematite p99 | Siderite peak memory | Hematite peak memory |
|---|---|---|---|---|
| `GET /` | 0.32 ms | 0.15 ms | 7.2 MB | 3.0 MB |
| `POST /echo` | 0.55 ms | 0.16 ms | 7.3 MB | 3.1 MB |
| `GET /todos` | 1.02 ms | 1.47 ms | 11.2 MB | 10.4 MB |
| `GET /todos/1` | 0.76 ms | 1.11 ms | 11.6 MB | 10.6 MB |
| `POST /todos` (`NORMAL`) | 4.34 ms | 5.73 ms | 14.4 MB | 21.3 MB |
| `POST /todos` (`FULL`) | 3.31 ms | 7.44 ms | 13.5 MB | 13.5 MB |

With `synchronous=FULL`, Hematite used only 57 % of its core: it spends the
rest of the time waiting for the disk, one commit at a time on the event loop.

## In process

The same models, inputs and queries as Siderite's Criterion suites.

| Benchmark | Siderite | Hematite | Ratio |
|---|---|---|---|
| `routing/static` | 695 ns | 87 ns | 8.0× faster |
| `routing/path_param` | 852 ns | 166 ns | 5.1× faster |
| `extract/json_validate_respond` | 2,526 ns | 613 ns | 4.1× faster |
| `validation/parse_value/valid` | 8,793 ns | 2,578 ns | 3.4× faster |
| `validation/parse_json/valid` | 12,509 ns | 4,573 ns | 2.7× faster |
| `validation/parse_value/invalid_20_errors` | 7,806 ns | 3,762 ns | 2.1× faster |
| `orm/queryset_build` | 895 ns | 156 ns | 5.7× faster |
| `orm/compile/sqlite` | 337 ns | 195 ns | 1.7× faster |
| `orm/compile/postgres` | 358 ns | 199 ns | 1.8× faster |
| `orm/sqlite_fetch_100_rows` | 18.8 µs | 24.6 µs | 1.3× slower |
| `orm/get_by_pk` | 1.8 µs | 6.8 µs | 3.8× slower |

For `get_by_pk`, the same lookup written as plain SQL takes 3.8 µs in Blood
and 0.33 µs with `rusqlite` in Rust.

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
  `rusqlite`. Both used WAL and ten readers.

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
