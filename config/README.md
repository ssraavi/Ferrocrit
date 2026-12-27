# ferro.config

Reads typed settings, on top of Blood's `pkg/config`.

```blood
@derive(config.Config)
struct Settings {
    @config.Config(key: "database.url", env: "DATABASE_URL")
    url: std.Redacted<str>,
    @config.Config(key: "debug")
    debug: bool = false,
}

let settings = ferro.config.load<Settings>(
    ferro.config.Sources { env: ["DATABASE_URL"] },
)?
```

Later sources win: `ferrocrit.toml`, `.env`, then the environment variables
listed in `env`. Missing files are skipped. A field without a default is
required.

`load` reports every missing or wrong value at once and never prints a value.
Wrap secrets in `std.Redacted`, so that they do not reach a log either.

`ServerSettings` holds the usual settings of a server:

```toml
[server]
host = "0.0.0.0"
port = 8080
workers = 4
threads = 16
```

`FERRO_HOST`, `FERRO_PORT`, `FERRO_WORKERS` and `FERRO_THREADS` override them.
Pass `server_env()` as `env`, and turn the result into a `ServeConfig` with
`serve_config()`.
