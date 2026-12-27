# ferro.mysql

Runs `ferro.orm` querysets on MySQL 8.

```blood
let config = ferro.mysql.Config {
    user: "app",
    password,
    database: "shop",
}
provide { ferro.mysql.Open(config) } {
    let users = ferro.orm.objects<User>().all()?
}
```

> The connection is **not encrypted**. Use it on one machine or a private
> network only.

| Setting | Default | Meaning |
|---|---|---|
| `host`, `port` | `127.0.0.1`, 3306 | The server |
| `max_connections` | 16 | Most connections open at once |
| `timeout_ms` | 30000 | Longest wait for an answer or a free connection |
| `allow_key_retrieval` | `false` | Asks the server for its public key |

Both `caching_sha2_password` and `mysql_native_password` work. The first needs
the server's public key once after each start of the server. Someone who
controls the network could send another key and learn the password, so
`allow_key_retrieval` is off until you turn it on.

## Differences from SQLite and PostgreSQL

- **`eq` ignores case and accents** with MySQL's default collation:
  `col("name").eq("alice")` also finds `Alice`, and a `unique` column refuses
  the second of the two. Create the column or the database with
  `COLLATE utf8mb4_0900_as_cs` where they must differ, such as for user names
  and tokens.
- **Hand-written queries** may start with `SELECT`, `WITH`, `SHOW`, `TABLE`,
  `VALUES`, `EXPLAIN`, `DESCRIBE` or `CHECK`, in any case. `fetch` fails with
  `Usage` when another statement without parameters returns rows, for example
  one that starts with a comment.

Queries block their thread, so mark routes that use them `blocking()`.
