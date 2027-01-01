# ferro.mongo

Runs `ferro.orm` querysets on MongoDB. The model's table is the collection, and
its primary key is `_id`.

```blood
let config = ferro.mongo.Config {
    database: "shop"
    security: .System
}
provide { ferro.mongo.Open(config) } {
    let adults = ferro.orm.objects<User>()
        .filter(ferro.orm.col("age").ge(18i64))
    let users = ferro.mongo.all(adults)?
}
```

> Without `security` the connection is **not encrypted**. Use that on one
> machine or a private network only.

| Function | Effect |
|---|---|
| `all`, `first`, `get`, `count`, `exists` | Read |
| `create`, `bulk_create`, `update`, `delete` | Write |
| `create_indexes<M>()` | Creates the indexes of `unique` and `index` fields |

Filters, ordering, limits and offsets work. Joins, reports, locks and
transactions are refused with an error. For `auto` keys, the collection
`ferro_counters` holds the last number. `Server.command` runs any other command.

`user` and `password` log in with SCRAM-SHA-256. The settings `host`, `port`,
`max_connections`, `timeout_ms`, `security` and `server_name` work as in
[`ferro.mysql`](../mysql/README.md).
