# ferrocrit.sqlite

Runs `ferrocrit.orm` querysets on
[`bsqlite`](https://github.com/anomalyco/blood/blob/v0.0.23/pkg/bsqlite/README.md),
the SQLite engine that Blood's authors wrote in Blood. It reads and writes
ordinary SQLite 3 files.

```blood
let options = ferrocrit.sqlite.OpenOptions { synchronous: .Full }
provide { ferrocrit.sqlite.Open("app.db", options) } {
    ferrocrit.orm.Backend.script(ferrocrit.orm.create_table<User>(.Sqlite))?
    let users = ferrocrit.orm.objects<User>().all()?
}
```

In tests, `provide { std.sys.Clock.Live, ferrocrit.sqlite.Memory }` gives each
test its own empty database.

## Options

| Option | Default | Meaning |
|---|---|---|
| `synchronous` | `.Normal` | `.Full` flushes every commit. `.Normal` flushes at checkpoints, so a power failure can lose the latest commits |
| `max_readers` | 16 | Most connections opened for reads |
| `cache_kib` | 2000 | Page cache of each connection. `bsqlite` alone uses more |
| `busy_ms` | 5000 | How long to wait for another process's lock |

Files use write-ahead logging, and foreign keys are enforced.

## How it works

- One connection writes. `INSERT`, `UPDATE`, `DELETE` and `REPLACE` statements
  that wait for it run in one transaction and share its flush. Each is answered
  only after that commit.
- If a statement of such a group fails, the group is rolled back and each
  statement runs again on its own.
- Reads use their own connections, opened when needed.
- Each connection keeps up to 64 prepared statements.
- A connection that breaks is closed, and the next call opens another.

## Your own SQL

```blood
let cells = ferrocrit.orm.Backend.fetch(
    .Read,
    "SELECT count(*), max(id) FROM users WHERE age > ?",
    [sql.int(18)],
)?
let count = cells.next<i64>()?
let newest = cells.next<Option<i64>>()?
```

Pass `.Write` for a statement that changes data and returns rows.

## Limits

- There are no transactions across statements. Use `sql.sqlite` with
  `ferrocrit.orm.OverSql` and `sql.tx` for those.
- `bsqlite` is pre-alpha. It has no `WITH RECURSIVE`, `RIGHT` or `FULL` joins,
  `ATTACH`, `EXPLAIN` or loadable extensions, among others. Keep backups.
- A write that waits for the disk holds up its worker's event loop, unless its
  route is marked `blocking()`.
