# ferro.core

Routes, typed extraction, RFC 7807 errors, middleware, live connections,
documentation routes and a multi-core server.

```blood
layer Todos: ferro.core.App needs { ferro.orm.Backend } {
    fn info() -> ferro.openapi.Info {
        ferro.openapi.Info { title: "Todos", version: "1.0.0" }
    }

    fn routes(mut api: ferro.core.Api) {
        let one = api.route(.Get, "/todos/{id}", "get_todo")
            .path<i64>("id")
            .returns_json<Todo>(200)
            .fallible()
        api.add(move one)
    }

    fn handle(mut req: http.Request, route: u32) -> http.Response
        fails { ferro.core.ApiError } {
        match route {
            _ => get_todo(ferro.core.path<i64>(req, 0)?)?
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
| `form<T>(req)` | Fields of a URL-encoded or multipart form | 415 or 422 |
| `read_form(req)` | Fields and uploaded files | 415 or 422 |
| `bearer(req)`, `basic(req)` | `Authorization` header | 401 |
| `api_key(req, header)` | A key in a header | 401 |
| `cookie(req, name)` | A cookie | `.None` |

The credentials are only read. Check them yourself, and compare secrets with
`same_secret`.

`text(status, body)` and `json(status, value)` build responses.
`reply(status, value)` does too, for models with `output` names and for dates,
UUIDs, decimals and pages.

## Pages

```blood
let query = ferro.core.query<ferro.core.PageQuery>(req)?
ferro.core.reply(200, ferro.core.paginate(todos, query)?)
```

`PageQuery` reads `page` and `size`, and `paginate` also counts all rows.
`CursorQuery` and `paginate_after` continue after a key instead, which stays
fast in long lists. Document them with `returns_json<Page<Todo>>(200)`.

## Sessions

Sessions in the database end when the server says so:

```blood
let config = ferro.core.StoredSessionConfig {}
let session = ferro.core.Session.new()
session.set("theme", "dark")
ferro.core.start_session(ferro.core.text(200, "Hi"), "42", session, config)?
```

| Function | Effect |
|---|---|
| `start_session(response, owner, session, config)` | Logs in with a new cookie |
| `find_session(req, config)` | Returns the session of a request, if it has one |
| `end_session(response, req, config)` | Logs out every copy of this cookie |
| `end_sessions(owner)` | Logs out an owner on all devices |
| `delete_expired_sessions()` | Removes old rows; run it as a job now and then |

The cookie holds a random token and the table `ferro_sessions` only its digest,
so a copy of the database opens no session. Create the table with a migration
or with `create_tables([table_def<StoredSession>()])`.

Without a database, keep the session in a signed cookie:

```blood
let session = ferro.core.load_session(req, config)?
session.set("user", "42")
ferro.core.save_session(ferro.core.text(200, "Hi"), session, config)?
```

Clients can read such a session but not change it. An empty
session deletes the cookie. `SessionConfig.secret` needs at least 32 bytes;
keep it out of the source code.

**Logging out only deletes the browser's cookie.** The server keeps no list of
signed sessions, so a stolen copy works until it expires, after 14 days by
default.

Cookies are `SameSite=Lax`, so other sites cannot send them with a `POST`.
Never change data in a `GET` route.

## Large uploads

Files larger than a request body arrive in parts and go straight to disk, with
the [tus](https://tus.io) protocol. Its clients continue where they stopped
when a connection breaks.

```blood
let uploads = ferro.core.UploadConfig { folder: "data/uploads" }

// In `routes`: adds four routes, in this order.
ferro.core.add_upload_routes(mut api, uploads)

// In `handle`, for each of the four, after checking who is asking:
let step = ferro.core.receive_upload(req, uploads)?
if step.finished is .Some(file) {
    std.sys.Fs.rename(file.path, "data/videos/${file.id}")?
}
step.response
```

Set the client's chunk size to 2 MiB or less:

```js
new tus.Upload(file, { endpoint: "/uploads", chunkSize: 2 * 1024 * 1024 })
```

`max_size` is 1 GiB by default. Run `delete_old_uploads(uploads, max_age)` as a
job to remove what clients abandoned. Never use the client's `filename` as a
path. Whoever knows the address of an upload can continue or cancel it.

## Errors

Fail with `ApiError.not_found`, `bad_request`, `invalid`, `unprocessable`,
`internal` or `new(status, detail)`. `ApiError.from_orm` maps a missing row to
404 and a violated constraint to 409, and hides database messages.

## Documentation

`/openapi.json`, `/docs` (Swagger UI) and `/redoc` are always served.

| Call | Documents |
|---|---|
| `body<T>()`, `form<T>()`, `query<T>()`, `path<T>(name)` | Input |
| `returns_json<T>(status)`, `returns_text(status)` | The usual answer |
| `responds(status, text)`, `responds_json<T>(status, text)` | Further answers |
| `example_body(name, json)`, `example_response(name, json)` | Examples |
| `secured(scheme)` after `api.security(scheme, ..)` | Credentials |

These calls only document. The handler does the reading and checking.

## Middleware

Provide layers after `Adapter`. The last one sees a request first.

```blood
provide {
    Todos,
    ferro.core.Adapter,
    ferro.core.Compress(ferro.core.CompressOptions {}),
    ferro.core.SecureHeaders(ferro.core.SecurityPolicy {}),
} { ferro.core.serve(config)? }
```

| Layer | Effect |
|---|---|
| `Cors(options)` | Answers preflight requests and adds CORS headers |
| `SecureHeaders(policy)` | `nosniff`, frame, referrer, CSP and HSTS headers |
| `Compress(options)` | zstd or gzip for text of 1 KiB and more |
| `RateLimit(options)` | 429 with `Retry-After` |
| `StaticFiles(options)` | Files of a folder, with `ETag` and ranges |
| `HealthChecks` | `/health/live` and `/health/ready`; needs `Readiness` |
| `RequestIds` | `X-Request-Id` on every response |
| `AccessLog` | Reports each request to a `RequestLog`, such as `RequestLog.Stderr` |

Your own middleware is a layer too:

```blood
layer Stamp: http.App needs { http.App } {
    fn handle(mut req: http.Request) -> http.Response {
        http.App.handle(mut req).with_header("X-Stamp", "1")
    }
    ..
}
```

## Start, stop and jobs

`App` has more functions that you may write: `on_start` runs before the server
listens and can stop it with an error, and `on_stop` runs at the end.

`Jobs.enqueue(name, payload)` returns at once, and `on_job` does the work on
another thread. Provide `Jobs.Memory(capacity)` and use `serve_live`.

## WebSockets and event streams

```blood
fn handle(mut req: http.Request, route: u32) -> http.Response
    fails { ferro.core.ApiError } {
    match route {
        SOCKET => ferro.core.accept_socket(req, "lobby", [])?
        _ => ferro.core.event_stream(["lobby"], [])
    }
}

fn on_socket(mut socket: ferro.core.Socket, event: ferro.core.SocketEvent) {
    match event {
        .Opened => socket.subscribe(socket.state.clone())
        .Text(text) => ferro.core.Topics.publish(
            socket.state,
            ferro.core.Event { data: text.clone() },
        )
        _ => {}
    }
}
```

Provide `Topics.Memory` and call `serve_live`. `Topics.publish` works from
every handler and reaches the clients of all workers. Routes that accept live
connections must not be `blocking()`.

`accept_socket` refuses browser pages of other sites. List the ones you trust
in its last argument.

## Serving

```blood
provide { std.sys.Host, std.tasks.PoolTasks, Todos, ferro.core.Adapter } {
    ferro.core.serve(ferro.core.ServeConfig { port: 8000 })?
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

| Function | Serves |
|---|---|
| `serve(config)` | HTTP/1.1 |
| `serve_tls(config, certificate)` | HTTP/1.1 over TLS 1.3 |
| `serve_live(config, extras)` | Either, with live connections and jobs |
| `serve_http2(config, certificate)` | HTTP/2, with TLS or behind a proxy |

`Certificate.load(chain, key)` reads PEM files. All but `serve` need
`tls.Tls`: provide `tls.awslc.Sys` and `tls.awslc.Live`, or `tls.Disabled`
when a proxy ends TLS. HTTP/2 uses one thread per
connection; see its [limits](../docs/STATUS.md#limits).

## Testing

`http.call` answers a request in memory, through the same routing and error
handling. See
[`main_tests.blood`](../examples/hello_world/main_tests.blood).
