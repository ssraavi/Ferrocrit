# Ferrocrit

A web framework for [Blood](https://github.com/anomalyco/blood) with typed
routes, Pydantic-style validation, OpenAPI 3.1, WebSockets, HTTP/2 and a
Django-style ORM.

<a href="https://buymeacoffee.com/ssraavi">
  <img alt="Buy me grapes" height="40"
    src="https://img.shields.io/badge/%F0%9F%8D%87_Buy_me_grapes-6f2da8?style=for-the-badge">
</a>

> **Experimental.** Most of it is new, and Blood itself is pre-alpha.
> Do not use it in production. [What works and what doesn't](docs/STATUS.md)

```blood
@derive(ferro.validation.Validate, std.Json)
struct Message {
    @ferro.validation.Validate(min_length: 1, max_length: 280)
    message: str,
}

pub layer Hello: ferro.core.App {
    fn info() -> ferro.openapi.Info {
        ferro.openapi.Info { title: "Hello", version: "1.0.0" }
    }

    fn routes(mut api: ferro.core.Api) {
        let echo = api.route(.Post, "/echo", "echo")
            .body<Message>()
            .returns_json<Message>(200)
        api.add(move echo)
    }

    fn handle(mut req: http.Request, route: u32) -> http.Response
        fails { ferro.core.ApiError } {
        let message = ferro.core.json_body<Message>(req)?
        ferro.core.json(200, message)
    }
}
```

Invalid input is answered with a `422` problem document that lists every
error. The API is described at `/openapi.json`, `/docs` and `/redoc`.

## Try it

You need Blood 0.0.30 and Clang 16 or newer.
[Install Blood](https://github.com/anomalyco/blood#get-started), then:

```sh
blood pkg fetch
blood run examples.hello_world.main
curl 'http://127.0.0.1:8000/hello/world?shout=yes'
```

To use it in your own project, see [Installation](docs/INSTALL.md).

## Packages

| Package | Contents |
|---|---|
| [`ferro.core`](core/README.md) | Routes, extractors, middleware, live connections, server |
| [`ferro.validation`](validation/README.md) | Decoding, rules, JSON Schema |
| [`ferro.openapi`](openapi/README.md) | OpenAPI document and pages |
| [`ferro.orm`](orm/README.md) | Models, querysets, relations, reports, migrations |
| [`ferro.sqlite`](sqlite/README.md) | SQLite backend on Blood's `bsqlite` |
| [`ferro.mysql`](mysql/README.md) | MySQL 8 backend |
| [`ferro.mongo`](mongo/README.md) | Querysets on MongoDB |
| [`ferro.wire`](wire/README.md) | Connections and pools for both drivers |
| [`ferro.cache`](cache/README.md) | Cache for text and models |
| [`ferro.config`](config/README.md) | Settings from files and the environment |
| [`ferro.cli`](cli/README.md) | Command line: serve, migrate, inspect |

| Example | Shows |
|---|---|
| `examples/hello_world` | The smallest application |
| `examples/chat` | WebSockets, event streams, sessions, uploads, middleware, TLS and HTTP/2 |
| `examples/shop` | Migrations, joins, settings, a cache and the command line |
| `bench/todo` | A CRUD API on SQLite |

## Performance

| Request | Throughput |
|---|---|
| `GET /` (text) | 263,085 req/s |
| `POST /echo` (JSON) | 244,177 req/s |
| `GET /todos/1` (SQLite, by key) | 86,304 req/s |
| `GET /todos` (SQLite, 20 rows) | 40,167 req/s |
| `POST /todos` (SQLite) | 38,586 req/s |
| `POST /todos` (SQLite, every commit flushed) | 36,238 req/s |

One server core and 32 connections, on Blood 0.0.24.
[Method, caveats and a comparison with a Rust framework](docs/BENCHMARKS.md)

## Development

```sh
blood check
blood test
blood lint
blood build examples.chat.main -o build/chat
python3 tools/live.py build/chat
```

`tools/live.py` checks the server over real sockets. `tests/databases` checks
the ORM against a running database:

```sh
blood build tests.databases.main -o build/databases
build/databases 'postgres://user:password@localhost/scratch'
build/databases 'mysql://user:password@localhost/scratch'
build/databases 'mongodb://localhost/scratch'
```

It creates and drops tables, so give it a database of its own. With Docker,
one command starts the supported servers and another checks all of them:

```sh
python3 tools/databases.py start
python3 tools/databases.py check build/databases
python3 tools/databases.py stop
```

[Tear models](tests/models/README.md) test a running server with generated
requests.

Lines are at most 79 characters, except SQL, JSON, HTML and other text that
cannot be split. See also [Architecture](docs/ARCHITECTURE.md).

## License

[MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), at your option.
