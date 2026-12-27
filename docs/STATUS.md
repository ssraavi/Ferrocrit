# Status

What works, what is missing and what to know before you use Ferrocrit 0.1.0.
It targets Blood 0.0.23.

## What works

| Package | Status |
|---|---|
| `ferrocrit.core` | Routing, extractors, problem documents, blocking routes, server |
| `ferrocrit.validation` | Typed decoding, constraints, every error at once, JSON Schema |
| `ferrocrit.openapi` | OpenAPI 3.1 document, Swagger UI and ReDoc |
| `ferrocrit.orm` | Models, filters, ordering, limits, create, update and delete |
| `ferrocrit.sqlite` | SQLite files and databases in memory |

PostgreSQL is not ready: its SQL is tested as text only, never against a
server.

## What is missing

- **Validation:** patterns, URLs, separate names for output, custom
  validators, maps, tuples, dates, UUIDs and decimals.
- **OpenAPI:** security schemes, several responses per operation, examples
  and schema name conflict checks.
- **Core:** middleware, WebSocket, SSE, forms, multipart, static files,
  sessions, security extractors, rate limits, pagination, background tasks,
  health checks, lifespan hooks, response compression, HTTP/2 and TLS.
- **ORM:** relations, joins, aggregates, annotations, window functions,
  subqueries, cursors, signals, bulk writes, row locks, transactions through
  the ORM, migrations, MySQL and MongoDB.
- **Tooling:** a command line, caching and configuration.

Some of these exist in Blood's own packages (`pkg/http`, `pkg/sql`) and need
only a Ferrocrit surface.

## What to know

- **Handlers run on the event loop by default.** A slow one delays the other
  connections of its worker. Mark its route [`blocking()`](../core/README.md)
  to run it on a thread.
- **Waiting SQLite writes share a commit.** Each is still answered only after
  its commit, and a failed one does not affect the others.
- **Routes state their documentation.** Blood attributes cannot read a plain
  function's signature, so inputs and outputs are written next to the path.
  Nothing checks that a handler reads what its route documents.
- **Column names in filters are strings.** A misspelled one fails when the
  query runs. Names in `ordering` are checked at compile time.
- **`get` by primary key sends no `LIMIT 2`.** At most one row can match, so
  the limit would only add work.
- **`icontains` ignores case for A to Z only** on SQLite.
- **Bodies over 2 MiB** are answered with 413 in plain text, not a problem
  document, because `pkg/http` refuses them before the application runs.
- **Invalid Unicode in JSON is replaced.** A lone surrogate such as
  `"\ud800"` becomes U+FFFD instead of an error.
- **HTTP/1.0 connections close after each response,** even when the client
  asks to keep them open.
- **SQLite is Blood's `bsqlite`,** not the C library. Read its
  [limits](https://github.com/anomalyco/blood/blob/v0.0.23/pkg/bsqlite/README.md)
  before trusting it with data.
