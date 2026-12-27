# Benchmarks

Ferrocrit against [Siderite](https://github.com/ssraavi/siderite), the Rust
framework it was ported from, at commit `2a355e3`. Measured on 2026-12-26.

**In short:** Ferrocrit is faster in every workload except `GET /todos` with
20 rows, where the two are level.

These are results from one small virtual machine. Expect the direction to hold
elsewhere, not the exact numbers.

## HTTP

One core for the server, another for `wrk` with 32 keep-alive connections.
Medians of five paired trials of 8 seconds. Every response was 2xx.

| Request | Siderite req/s | Ferrocrit req/s | Change | Server CPU per request |
|---|---|---|---|---|
| `GET /` (text) | 205,701 | 259,535 | +26 % * | 4.8 → 3.8 µs |
| `GET /hello/world` (path) | 145,251 | 237,542 | +64 % | 6.9 → 4.2 µs |
| `POST /echo` (JSON) | 95,301 | 228,075 | +139 % | 10.5 → 4.4 µs |
| `GET /todos` (20 rows) | 36,705 | 37,118 | +1 % | 27.1 → 26.9 µs |
| `GET /todos/1` (by key) | 49,173 | 76,157 | +55 % | 20.3 → 13.1 µs |
| `POST /todos` (WAL, `NORMAL`) | 24,407 | 36,343 | +49 % | 36.5 → 22.9 µs |
| `POST /todos` (WAL, `FULL`) | 13,144 | 33,624 | +156 % | 63.9 → 28.0 µs |

\* `wrk` cannot send much more than this from one core, so the real gain may
be larger.

| Request | Siderite p99 | Ferrocrit p99 | Siderite peak memory | Ferrocrit peak memory |
|---|---|---|---|---|
| `GET /` | 0.21 ms | 0.23 ms | 7.1 MB | 4.1 MB |
| `POST /echo` | 0.66 ms | 0.29 ms | 7.2 MB | 4.1 MB |
| `GET /todos` | 1.11 ms | 1.55 ms | 11.3 MB | 9.6 MB |
| `GET /todos/1` | 0.80 ms | 0.69 ms | 11.6 MB | 9.5 MB |
| `POST /todos` (`NORMAL`) | 4.25 ms | 4.72 ms | 14.3 MB | 14.7 MB |
| `POST /todos` (`FULL`) | 3.18 ms | 1.93 ms | 13.4 MB | 15.3 MB |

### Why flushed inserts are fast

`POST /todos` is a blocking route in both applications, so 32 clients have
several inserts waiting at once. Ferrocrit commits the waiting ones together
with one flush. In a two-second run under `strace`, 601 calls to `fdatasync`
covered 13,345 inserts. Every one is on disk before it is answered.

The gain needs overlapping writes. A single client waits for one flush per
insert, as in Siderite.

## In process

The same models, inputs and queries as Siderite's Criterion suites.

| Benchmark | Siderite | Ferrocrit | Ratio |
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
| `orm/sqlite_fetch_100_rows` | 20.0 µs | 16.2 µs | 1.2× faster |
| `orm/get_by_pk` | 1.75 µs | 0.68 µs | 2.6× faster |

## Two ways to reach SQLite

Ferrocrit first used Blood's `sql.sqlite` adapter, and every database workload
was 15 to 52 % slower than in Siderite. The engine under it, `bsqlite`, was not
the reason. These are single statements on a file in WAL mode, one core:

| Statement | C SQLite 3.45.1 | `bsqlite` directly | Through `sql.sqlite` |
|---|---|---|---|
| Select by key | 0.94 µs | 0.91 µs | 9.0 µs |
| Select 20 rows | 2.8 µs | 6.3 to 8.4 µs | 16.8 µs |
| Insert, `RETURNING` | 11 µs | 14 to 15 µs | 23.5 µs |

For every query the adapter reads the column names again, converts each cell
twice and builds an index of the columns. `ferrocrit.sqlite` skips that. It
keeps prepared statements, runs them where they are stored, and decodes rows
by position.

| HTTP workload | Through `sql.sqlite` | `ferrocrit.sqlite` |
|---|---|---|
| `GET /todos` | 29,200 req/s | 37,118 req/s |
| `GET /todos/1` | 39,360 req/s | 76,157 req/s |
| `POST /todos` (`NORMAL`) | 20,345 req/s | 36,343 req/s |
| `POST /todos` (`FULL`) | 6,533 req/s | 33,624 req/s |

The inserts also gained from blocking routes and shared commits.

## The `blood-sqlite` fork

[`grierj/blood-sqlite`](https://github.com/grierj/blood-sqlite) is a fork of
`bsqlite` and `sql.sqlite`. At commit `c3a7122`, Ferrocrit's tests and models
pass on it after adding one error case. Medians of five trials of 4 seconds:

| HTTP workload | Bundled `bsqlite` | Fork |
|---|---|---|
| `GET /todos` | 37,860 req/s | 42,780 req/s |
| `GET /todos/1` | 75,242 req/s | 72,518 req/s |
| `POST /todos` (`NORMAL`) | 36,248 req/s | 36,480 req/s |
| `POST /todos` (`FULL`) | 31,589 req/s | 31,007 req/s |

Its adapter is also faster: a lookup by key through `OverSql` takes 0.90 µs
instead of 3.5 µs. Ferrocrit stays on the engine that ships with Blood.
Running statements in place is an idea taken from the fork.

## What to keep in mind

- **Siderite does more.** Its request path includes tokio, a middleware stack,
  dependency injection and hooks that Ferrocrit has not ported. Part of the gap
  is missing features.
- **The in-process requests differ slightly.** Siderite receives a request
  that is already built; Ferrocrit also parses the HTTP bytes. This favours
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
  --ferrocrit build --output results.json
```

The HTTP runner needs `wrk`, `taskset` and two cores. It checks that every
answered `POST /todos` left a row in the database. `tools/parity.py` checks
that both applications answer the same requests alike. Raw results, every trial
included, are in [`bench/results`](../bench/results).
