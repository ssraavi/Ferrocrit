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

Queries block their thread, so mark routes that use them `blocking()`.
