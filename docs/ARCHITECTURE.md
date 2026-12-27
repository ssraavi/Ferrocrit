# Architecture

## Packages

```mermaid
flowchart TD
    app[Your application] --> core[ferrocrit.core]
    app --> orm[ferrocrit.orm]
    app --> validation[ferrocrit.validation]
    core --> openapi[ferrocrit.openapi]
    core --> orm
    core --> validation
    core --> http[pkg/http]
    openapi --> validation
    app --> sqlite[ferrocrit.sqlite]
    sqlite --> orm
    sqlite --> bsqlite[pkg/bsqlite]
    orm --> sql[pkg/sql]
```

| Package | Responsibility | Host access |
|---|---|---|
| `ferrocrit.validation` | Decode, coerce and check input; JSON Schema | None |
| `ferrocrit.openapi` | OpenAPI 3.1 document and documentation pages | None |
| `ferrocrit.orm` | Models, expressions, SQL compiler, querysets | Clock, through `sql` |
| `ferrocrit.sqlite` | Connections and prepared statements on `bsqlite` | Files and clock |
| `ferrocrit.core` | Routes, extractors, problem documents, server | Network and scheduler |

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

## Derives

`@derive(ferrocrit.validation.Validate)` writes three functions:

- `read` reads every field into an `Option`, reports unknown keys, and only
  then unwraps. One response therefore lists all errors, in field order.
- `describe` adds each field to an object schema.
- `schema` registers the model once and returns a `$ref`.

`@derive(ferrocrit.orm.Model)` writes the table name, key, columns, default
ordering, insert values and a decoder that reads cells by position. Both
refuse invalid attributes at compile time.

## Querysets

A `QuerySet<M>` holds a `Plan`. The terminal functions compile it to SQL text
plus parameters and run one statement. User values are always bound, never
pasted into the text. Equal plans produce equal text, so the connection's
statement cache is reused.

Statements run on a `Backend` service with two implementations:

- `ferrocrit.sqlite.Open` keeps one writer and opens readers when needed. The
  reader used last is reused first. Writes that wait for each other share one
  commit. If one of them fails, the group is rolled back and each runs again on
  its own, so a failure affects only its own statement.
- `ferrocrit.orm.OverSql` runs on any `sql.Db` layer.

## Serving

`serve` starts one worker per core. Each has its own listener on the same port
(`SO_REUSEPORT`) and its own event loop, and the kernel spreads connections.

Next to each event loop, 16 threads run the handlers of routes marked
`blocking()`. The loop queues such a request and answers others meanwhile. It
still answers one connection's requests in order.

The signal watcher opens before the workers start. Threads inherit blocked
signals, and a signal that reaches a thread without that block would end the
process at once. After SIGINT or SIGTERM, requests in flight get five seconds.
