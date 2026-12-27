# Ferrocrit

A web framework for [Blood](https://github.com/anomalyco/blood) with typed
routes, Pydantic-style validation, OpenAPI 3.1 and a Django-style ORM. It is a
port of [Siderite](https://github.com/ssraavi/siderite), which is written in
Rust.

> **Experimental.** This is a first slice of Siderite, not all of it, and
> Blood itself is pre-alpha. Do not use it in production.
> [What is and isn't ported](docs/MIGRATION.md)

```blood
@derive(ferrocrit.validation.Validate, std.Json)
struct Message {
    @ferrocrit.validation.Validate(min_length: 1, max_length: 280)
    message: str,
}

pub layer Hello: ferrocrit.core.App {
    fn info() -> ferrocrit.openapi.Info {
        ferrocrit.openapi.Info { title: "Hello", version: "1.0.0" }
    }

    fn routes(mut api: ferrocrit.core.Api) {
        let echo = api.route(.Post, "/echo", "echo")
            .body<Message>()
            .returns_json<Message>(200)
        api.add(move echo)
    }

    fn handle(mut req: http.Request, route: u32) -> http.Response
        fails { ferrocrit.core.ApiError } {
        let message = ferrocrit.core.json_body<Message>(req)?
        ferrocrit.core.json(200, message)
    }
}
```

Invalid input is answered with a `422` problem document that lists every
error. The API is described at `/openapi.json`, `/docs` and `/redoc`.

## Try it

You need Blood 0.0.23 and Clang 16 or newer.
[Install Blood](https://github.com/anomalyco/blood#get-started), then:

```sh
blood run examples.hello_world.main
curl 'http://127.0.0.1:8000/hello/world?shout=yes'
```

## Packages

| Package | Contents |
|---|---|
| [`ferrocrit.core`](core/README.md) | Routes, extractors, errors, server |
| [`ferrocrit.validation`](validation/README.md) | Decoding, rules, JSON Schema |
| [`ferrocrit.openapi`](openapi/README.md) | OpenAPI document and pages |
| [`ferrocrit.orm`](orm/README.md) | Models, querysets, SQL compiler |
| [`ferrocrit.sqlite`](sqlite/README.md) | SQLite backend on Blood's `bsqlite` |

`examples/hello_world` is the smallest application, and `bench/todo` is a CRUD
API on SQLite.

## Compared with Siderite

| | Siderite | Ferrocrit |
|---|---|---|
| `POST /echo` (JSON) | 95,301 req/s | 228,075 req/s |
| `GET /todos/1` (SQLite, by key) | 49,173 req/s | 76,157 req/s |
| `GET /todos` (SQLite, 20 rows) | 36,705 req/s | 37,118 req/s |
| `POST /todos` (SQLite) | 24,407 req/s | 36,343 req/s |
| `POST /todos` (SQLite, every commit flushed) | 13,144 req/s | 33,624 req/s |

One server core and 32 connections.
[All results, method and caveats](docs/BENCHMARKS.md)

## Development

```sh
blood check
blood test
blood lint
```

[Tear models](tests/models/README.md) test a running server with generated
requests.

Lines are at most 79 characters, except SQL, JSON, HTML and other text that
cannot be split. See also [Architecture](docs/ARCHITECTURE.md).

## License

[MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), at your option.
