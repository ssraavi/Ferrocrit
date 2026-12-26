# hematite.core

Routes, typed extraction, RFC 7807 errors, documentation routes and a
multi-core server.

```blood
layer Todos: hematite.core.App needs { hematite.orm.Backend } {
    fn info() -> hematite.openapi.Info {
        hematite.openapi.Info { title: "Todos", version: "1.0.0" }
    }

    fn routes(mut api: hematite.core.Api) {
        let one = api.route(.Get, "/todos/{id}", "get_todo")
            .path<i64>("id")
            .returns_json<Todo>(200)
            .fallible()
        api.add(move one)
    }

    fn handle(mut req: http.Request, route: u32) -> http.Response
        fails { hematite.core.ApiError } {
        match route {
            _ => get_todo(hematite.core.path<i64>(req, 0)?)?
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
provide { std.sys.Host, std.tasks.PoolTasks, Todos, hematite.core.Adapter } {
    hematite.core.serve(hematite.core.ServeConfig { port: 8000 })?
}
```

The server listens on `127.0.0.1` unless you set `addr: http.ANY_ADDR`. It
starts one worker per core unless you set `workers`. Handlers are synchronous:
a slow one delays the other connections of its worker. Bodies are limited to
2 MiB.

## Testing

`http.call` answers a request in memory, through the same routing and error
handling. See
[`main_tests.blood`](../examples/hello_world/main_tests.blood).
