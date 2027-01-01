# ferro.mysql

Runs `ferro.orm` querysets on MySQL 8.

```blood
let config = ferro.mysql.Config {
    user: "app",
    password,
    database: "shop",
    security: .System,
}
provide { ferro.mysql.Open(config) } {
    let users = ferro.orm.objects<User>().all()?
}
```

> Without `security` the connection is **not encrypted**. Use that on one
> machine or a private network only.

| Setting | Default | Meaning |
|---|---|---|
| `host`, `port` | `127.0.0.1`, 3306 | The server |
| `max_connections` | 16 | Most connections open at once |
| `timeout_ms` | 30000 | Longest wait for an answer or a free connection |
| `security` | `.Plain` | `.System` encrypts and trusts the authorities of the operating system, `.Roots(pem)` only the given ones |
| `server_name` | `host` | The name that the certificate has to contain |
| `allow_key_retrieval` | `false` | Asks the server for its public key |

Encrypted connections use TLS 1.3 and need `tls.Tls`: provide `tls.awslc.Sys`
and `tls.awslc.Live`, or `tls.Disabled` with `.Plain`. A server that offers no
TLS is refused; the driver never continues without it.

Both `caching_sha2_password` and `mysql_native_password` work. Without
encryption, the first needs the server's public key once after each start of
the server. Someone who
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
