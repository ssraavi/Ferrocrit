# ferrocrit.core

Routes, typed extraction, RFC 7807 errors, documentation routes and a
multi-core server.

```blood
layer Todos: ferrocrit.core.App needs { ferrocrit.orm.Backend } {
    fn info() -> ferrocrit.openapi.Info {
        ferrocrit.openapi.Info { title: "Todos", version: "1.0.0" }
    }

    fn routes(mut api: ferrocrit.core.Api) {
        let one = api.route(.Get, "/todos/{id}", "get_todo")
            .path<i64>("id")
            .returns_json<Todo>(200)
            .fallible()
        api.add(move one)
    }

    fn handle(mut req: http.Request, route: u32) -> http.Response
        fails { ferrocrit.core.ApiError } {
        match route {
            _ => get_todo(ferrocrit.core.path<i64>(req, 0)?)?
        }
    }
}
```

`handle` receives the position of the matched route: 0 for the first one that
`routes` adds. Name the positions with constants, and keep both lists in step.

## Extractors

| Call | Reads | Failure |
|---|---|---|
| `json_body<T>(req)` | JSON body | 415, or 422 with every error |
| `query<T>(req)` | Query string; repeated keys become a list | 422 |
| `path<T>(req, index)` | Path parameter by position | 422 |

`text(status, body)` and `json(status, value)` build responses.

## Errors

Fail with `ApiError.not_found`, `bad_request`, `invalid`, `unprocessable`,
`internal` or `new(status, detail)`. `ApiError.from_orm` maps a missing row to
404 and a violated constraint to 409, and hides database messages.

## Documentation

`/openapi.json`, `/docs` (Swagger UI) and `/redoc` are always served.

## Serving

```blood
provide { std.sys.Host, std.tasks.PoolTasks, Todos, ferrocrit.core.Adapter } {
    ferrocrit.core.serve(ferrocrit.core.ServeConfig { port: 8000 })?
}
```

The server listens on `127.0.0.1` unless you set `addr: http.ANY_ADDR`. It
starts one worker per core unless you set `workers`. Bodies are limited to
2 MiB.

A handler runs on its worker's event loop, so a slow one delays the worker's
other connections. Mark a route that waits for a disk or another service:

```blood
let create = api.route(.Post, "/todos", "create_todo").blocking()
```

Its handler then runs on one of `blocking_threads` threads, 16 per worker by
default. Writes that wait for each other this way share a commit. When 1,024
requests are waiting or running, further ones are answered with 503.

## Testing

`http.call` answers a request in memory, through the same routing and error
handling. See
[`main_tests.blood`](../examples/hello_world/main_tests.blood).
