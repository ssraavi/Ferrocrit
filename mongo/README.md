# ferro.mongo

Runs `ferro.orm` querysets on MongoDB. The model's table is the collection, and
its primary key is `_id`.

```blood
let config = ferro.mongo.Config { database: "shop" }
provide { ferro.mongo.Open(config) } {
    let adults = ferro.orm.objects<User>()
        .filter(ferro.orm.col("age").ge(18i64))
    let users = ferro.mongo.all(adults)?
}
```

> The connection is **not encrypted**, and the driver has been tested with
> FerretDB, not yet with a real MongoDB server.

| Function | Effect |
|---|---|
| `all`, `first`, `get`, `count`, `exists` | Read |
| `create`, `bulk_create`, `update`, `delete` | Write |
| `create_indexes<M>()` | Creates the indexes of `unique` and `index` fields |

Filters, ordering, limits and offsets work. Joins, reports, locks and
transactions are refused with an error. For `auto` keys, the collection
`ferro_counters` holds the last number. `Server.command` runs any other command.

`user` and `password` log in with SCRAM-SHA-256. The settings `host`, `port`,
`max_connections` and `timeout_ms` work as in
[`ferro.mysql`](../mysql/README.md).
