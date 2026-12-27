# ferro.cli

The command line of an application. Call it from `main`:

```blood
let project = ferro.cli.Project {
    migrations: migrations(),
    tables: [ferro.orm.table_def<User>()],
}
provide {
    ferro.sqlite.Open("app.db", ferro.sqlite.OpenOptions {}),
    ferro.core.Jobs.None,
    ferro.core.Topics.None,
    Users,
    ferro.core.Adapter,
} {
    ferro.cli.run(std.os.args(), project)
}
```

| Command | Effect |
|---|---|
| `serve` | Serves until SIGINT or SIGTERM. Takes `--host`, `--port`, `--workers` and `--threads` |
| `routes` | Lists the routes |
| `openapi` | Prints the OpenAPI document |
| `migrate` | Runs the migrations that are still missing |
| `revert VERSION` | Undoes the migrations after `VERSION` |
| `status` | Lists the migrations and whether they have run |
| `diff` | Prints SQL for missing tables and columns |
| `secret` | Prints a random secret for sessions |

The exit status is 0 for success, 1 for a failure and 2 for a wrong command
line. [`examples/shop`](../examples/shop/main.blood) is a complete program.
