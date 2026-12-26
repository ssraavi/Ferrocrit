# From Siderite to Hematite

What was ported, how each Rust construct maps to Blood, and what is missing.
Ported from Siderite commit `2a355e3` to Blood 0.0.23.

## Status by crate

| Siderite crate | Hematite package | Status |
|---|---|---|
| `siderite-validation` | `hematite.validation` | Partly ported |
| `siderite-openapi` | `hematite.openapi` | Partly ported |
| `siderite-core` | `hematite.core` | Partly ported |
| `siderite-orm` | `hematite.orm` | Partly ported |
| `siderite-backends` | `hematite.sqlite`, `hematite.orm.OverSql` | SQLite runs; PostgreSQL SQL is compiled and tested as text only |
| `siderite-macros` | Compile-time derives | `Validate` + `Schema` and `Model` |
| `siderite-bench`, `benchmarks/` | `bench/` | Four Criterion suites and the plain and SQLite HTTP suites |
| `siderite` (facade) | None | Applications depend on the packages directly |
| `siderite-cli` | None | Not ported |
| `siderite-migrations` | None | Not ported |
| `siderite-cache` | None | Not ported |
| `siderite-sessions` | None | Not ported |
| `siderite-config` | None | Not ported |
| `siderite-sql-macros` | None | Not ported |
| `siderite-testkit` | None | `http.call` and `hematite.sqlite.Memory` cover the basics |

## Not ported within the ported packages

- **Validation:** `pattern`, `url`, `serialization_alias`, `rename_all`,
  hooks and custom validators, `Dump` options, `Change<T>`, `FieldsSet`, maps,
  tuples, constrained types, dates, UUIDs and decimals.
- **OpenAPI:** security schemes, several responses per operation, examples,
  schema name conflict checks.
- **Core:** middleware, WebSocket, SSE, forms, multipart, static files,
  sessions, security extractors, rate limits, pagination, background tasks,
  health checks, lifespan hooks, response compression, HTTP/2 and TLS.
- **ORM:** relations, joins, `prefetch_related`, `select_related`,
  aggregates, annotations, window functions, subqueries, cursors, signals,
  bulk writes, row locks, transactions through the ORM, MySQL and MongoDB.

Some of these exist in Blood's own packages (`pkg/http`, `pkg/sql`) and need
only a Hematite surface.

## How constructs map

| Rust | Blood |
|---|---|
| `#[derive(Validate, Schema)]` | `@derive(hematite.validation.Validate)` |
| `#[field(min_length = 1)]` | `@hematite.validation.Validate(min_length: 1)` |
| `#[model_config(extra = "forbid")]` | `@hematite.validation.Validate(extra_forbid: true)` |
| `#[derive(Model)]` | `@derive(hematite.orm.Model)` |
| `#[model(table = "todos", ordering = ["-id"])]` | `@hematite.orm.Model(table: "todos", ordering: "-id")` |
| `#[get("/todos/{id}")] async fn` | A route in `App.routes`, an arm in `App.handle` |
| `Path<T>`, `Query<T>`, `Json<T>` arguments | `core.path<T>`, `core.query<T>`, `core.json_body<T>` calls |
| `Provided<Db>` | `needs { hematite.orm.Backend }` on the layer |
| `Result<T, ApiError>` | `-> T fails { ApiError }` |
| `Todo::objects(&db)` | `hematite.orm.objects<Todo>()` |
| `Todo::id.eq(id)` | `hematite.orm.col("id").eq(id)` |
| `async`/`await` on tokio | Synchronous handlers on one event loop per core |

## Differences to know about

- **Handlers block their worker.** A slow query delays the other connections
  of the same worker. Siderite moves SQLite writes to a blocking pool.
- **Routes state their documentation.** Blood attributes cannot read a plain
  function's signature, so inputs and outputs are written next to the path.
  Nothing checks that a handler reads what its route documents.
- **Column names in filters are strings.** Siderite's `Todo::id` is a typed
  constant; a misspelled column here fails when the query runs. Names in
  `ordering` are checked at compile time.
- **One pass instead of two.** Siderite prepares a JSON value and then hands
  it to Serde. Hematite decodes and validates together.
- **`get` by primary key sends no `LIMIT 2`.** At most one row can match, and
  Blood's SQLite engine is about 3 µs faster without it.
- **Bodies over 2 MiB** get `413` from both. Siderite answers with a problem
  document and Hematite with plain text, because `pkg/http` refuses the
  request before the application sees it.
- **Malformed JSON and path parameters** return the same status, location and
  code, but the message wording comes from a different parser.
- **HTTP/1.0 keep-alive does not work.** `pkg/http` keeps the connection open
  but strips the header that tells the client so, and the client waits. This
  affects `ab -k`, for example. HTTP/1.1 and plain HTTP/1.0 work.
- **SQLite is Blood's `bsqlite`,** not the C library. Read its
  [limits](https://github.com/anomalyco/blood/blob/v0.0.23/pkg/bsqlite/README.md)
  before trusting it with data.

## Checking parity

`tools/parity.py` sends the same requests to both frameworks and compares
status, media type, `Allow` header and body. JSON is compared by value.

```sh
python3 tools/parity.py hello \
  --siderite http://127.0.0.1:9101 --hematite http://127.0.0.1:9201
python3 tools/parity.py todo \
  --siderite http://127.0.0.1:9102 --hematite http://127.0.0.1:9202
```

At the time of the port, 29 of 29 `hello` cases and 14 of 14 `todo` cases
agree, OpenAPI documents included. Four of those compare codes and not
wording, as described above.

The SQL compiler tests are ported with their expected strings unchanged, for
SQLite and PostgreSQL.
