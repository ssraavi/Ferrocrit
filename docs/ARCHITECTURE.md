# Architecture

## Packages

```mermaid
flowchart TD
    app[Your application] --> core[ferro.core]
    app --> orm[ferro.orm]
    app --> validation[ferro.validation]
    core --> openapi[ferro.openapi]
    core --> orm
    core --> validation
    core --> http[pkg/http]
    openapi --> validation
    app --> sqlite[ferro.sqlite]
    sqlite --> orm
    sqlite --> bsqlite[pkg/bsqlite]
    orm --> sql[pkg/sql]
    app --> cli[ferro.cli]
    app --> config[ferro.config]
    app --> cache[ferro.cache]
    cli --> core
    config --> core
    cache --> validation
    app --> mysql[ferro.mysql]
    app --> mongo[ferro.mongo]
    mysql --> orm
    mongo --> orm
    mysql --> wire[ferro.wire]
    mongo --> wire
```

| Package | Responsibility | Host access |
|---|---|---|
| `ferro.validation` | Decode, coerce and check input; JSON Schema | None |
| `ferro.openapi` | OpenAPI 3.1 document and documentation pages | None |
| `ferro.orm` | Models, expressions, SQL compiler, querysets | Clock, through `sql` |
| `ferro.sqlite` | Connections and prepared statements on `bsqlite` | Files and clock |
| `ferro.mysql`, `ferro.mongo` | Protocols and connection pools | Network |
| `ferro.wire` | Buffered connections, byte reader, pool | Network |
| `ferro.core` | Routes, extractors, middleware, server | Network, files and scheduler |
| `ferro.cache` | Values with an expiry | Clock |
| `ferro.config` | Typed settings | Files and environment |
| `ferro.cli` | Commands of an application | Everything `ferro.core` has, and the terminal |

## A request

1. A worker's event loop parses the request and matches the route
   (`pkg/http`).
2. `Adapter` passes the route number to `App.handle`, or answers the
   documentation routes, `404` and `405` itself.
3. The handler runs on the event loop, or on a thread when its route is marked
   `blocking()`. It calls extractors. Each reads one part of the request and
   fails with an `ApiError` that lists every problem found.
4. A handler that fails is answered with an RFC 7807 problem document.

`Adapter` renders the OpenAPI document once, at startup. Duplicate routes or
operation ids stop the server before it listens.

Middleware is a layer of `http.App` that needs another `http.App`. Layers
wrap `Adapter`, so they also see the documentation routes and errors.

## Derives

`@derive(ferro.validation.Validate)` writes three functions:

- `read` reads every field into an `Option`, reports unknown keys, and only
  then unwraps. One response therefore lists all errors, in field order.
- `describe` adds each field to an object schema.
- `schema` registers the model once and returns a `$ref`.

`@derive(ferro.orm.Model)` writes the table name, key, columns, default
ordering, insert values and a decoder that reads cells by position. Both
refuse invalid attributes at compile time.

## Querysets

A `QuerySet<M>` holds a `Plan`. The terminal functions compile it to SQL text
plus parameters and run one statement. User values are always bound, never
pasted into the text. Equal plans produce equal text, so the connection's
statement cache is reused.

Statements run on a `Backend` service with three implementations:

- `ferro.sqlite.Open` keeps one writer and opens readers when needed. The
  reader used last is reused first. Writes that wait for each other share one
  commit. If one of them fails, the group is rolled back and each runs again on
  its own, so a failure affects only its own statement.
- `ferro.mysql.Open` speaks the MySQL protocol, with prepared statements.
  `ferro.wire` encrypts its connections and those of `ferro.mongo` when asked.
- `ferro.orm.OverSql` runs on any `sql.Db` layer.

`atomic` starts a transaction and passes its number. `InTx` sends every
statement of a block to that transaction, and a nested `atomic` becomes a
savepoint. `Observed` wraps a backend and tells a `Listener` about writes.

`ferro.mongo` does not use `Backend`. It turns the same `Plan` into commands,
and refuses what MongoDB cannot do in one collection.

## Serving

`serve` starts one worker per core. Each has its own listener on the same port
(`SO_REUSEPORT`) and its own event loop, and the kernel spreads connections.

Next to each event loop, 16 threads run the handlers of routes marked
`blocking()`. The loop queues such a request and answers others meanwhile. It
still answers one connection's requests in order.

## Live connections

`serve_live` adds one thread per worker, which runs a poller for all of the
worker's WebSockets.

1. The handler returns `accept_socket`, a response with an internal mark.
2. `Site` turns the mark into an upgrade. The event loop sends the `101` and
   gives the connection away.
3. The connection moves to the thread, which calls `App.on_socket`.

Event streams stay on the event loop, in the `SseHub` of `pkg/http`.
`Topics.publish` queues an event for every worker and wakes its thread, which
passes the event to the followers among its sockets and to the hub.

## HTTP/2

`serve_http2` does not use the event loops, because `pkg/http` offers HTTP/2
as a blocking connection. One thread accepts, and the others each serve one
connection. TLS negotiates the protocol. For HTTP/1.1 clients, a relay sends
requests to threads that run the application, because the handler that
`pkg/http` calls there may not use services.

## Start and stop

The signal watcher opens before the workers start. Threads inherit blocked
signals, and a signal that reaches a thread without that block would end the
process at once. `on_start` runs before the server listens. After SIGINT or SIGTERM, requests in flight get five seconds. Then the queued jobs are
finished, and `on_stop` runs.
