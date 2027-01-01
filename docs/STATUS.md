# Status

What works, what is missing and what to know before you use Ferrocrit 0.1.0.
It targets Blood 0.0.30.

## What works

| Package | Status |
|---|---|
| `ferro.core` | Routing, extractors, forms, uploads of any size, sessions, credentials, pagination, middleware, static files, WebSockets, server-sent events, jobs, health checks, lifespan hooks, TLS and HTTP/2 |
| `ferro.validation` | Typed decoding, constraints, patterns, URLs, your own rules, output names, maps, tuples, dates, UUIDs, decimals, JSON Schema |
| `ferro.openapi` | OpenAPI 3.1 with security schemes, several responses, examples and conflict checks; Swagger UI and ReDoc |
| `ferro.orm` | Querysets, relations, reports, window functions, subqueries, cursors, signals, bulk writes, row locks, transactions and migrations |
| `ferro.sqlite` | SQLite files and databases in memory |
| `ferro.mysql` | MySQL 8 |
| `ferro.mongo` | Querysets on one collection |
| `ferro.cache`, `ferro.config`, `ferro.cli` | Cache, settings and command line |

## How it was tested

| Database | Tested with |
|---|---|
| SQLite | `bsqlite` of Blood 0.0.30 |
| PostgreSQL | PostgreSQL 16, through `sql.pg` |
| MySQL | MySQL 8.0, with both password methods, and MariaDB 10.11 |
| MongoDB | MongoDB 8.0, with and without a login, and FerretDB 1.24 |

MySQL, MariaDB and MongoDB are checked with and without TLS, including that a
wrong name and an unknown authority are refused.

`tools/live.py` checks forms, large uploads, middleware, WebSockets, event
streams, TLS and HTTP/2 with real clients on Linux.

## Limits

- **`ferro.mysql` and `ferro.mongo` encrypt only when told to;** see
  `security` in [`ferro.mysql`](../mysql/README.md). Without it, use them on
  one machine or a private network only. They send no client certificates.
- **WebSockets need plain HTTP/1.1.** `pkg/http` cannot hand over an encrypted
  connection, so put a proxy in front that ends TLS. Event streams also work
  with `serve_live` over TLS.
- **HTTP/2 uses one thread per connection,** 64 by default, and answers the
  requests of a connection one after another. It has no WebSockets or event
  streams. 64 idle clients can therefore keep others waiting for up to
  `idle_ms`, a minute by default. On the internet, let a proxy speak HTTP/2.
- **Sessions in signed cookies cannot be ended by the server.** Use
  [stored sessions](../core/README.md#sessions) where a logout has to end
  every copy.
- **MySQL ignores case in `eq`** by default; see
  [`ferro.mysql`](../mysql/README.md).
- **TLS is version 1.3 only.** Clients that know only TLS 1.2 are refused.
- **Rate limits, topics, jobs and the cache belong to one process.** Several
  processes do not share them, and a crash loses waiting jobs.
- **Plain HTML forms hold uploads in memory,** within the 2 MiB limit of a
  body. Larger files need a client that sends
  [parts](../core/README.md#large-uploads), because `pkg/http` gives a request
  to the application only once its body is complete.
- **MongoDB has no joins, reports or transactions** here.
- **Migrations are written by hand.** `diff` prints SQL for missing tables and
  columns only; it does not notice changed or removed ones.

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
- **HTTP/1.0 connections close after each response,** even when the client
  asks to keep them open.
- **SQLite is Blood's `bsqlite`,** not the C library. Read its
  [limits](https://github.com/anomalyco/blood/blob/v0.0.30/pkg/bsqlite/README.md)
  before trusting it with data.
