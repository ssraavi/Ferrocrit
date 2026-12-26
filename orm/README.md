# hematite.orm

Django-style models and lazy querysets over Blood's `sql.Db` service.

```blood
@derive(hematite.orm.Model, sql.Row)
@hematite.orm.Model(table: "users", ordering: "-created,id")
struct User {
    @hematite.orm.Model(primary_key: true, auto: true)
    id: i64 = 0,
    @hematite.orm.Model(unique: true)
    email: str,
    created: i64,
    age: Option<i64>,
}

fn adults() -> Vec<User> needs { sql.Db } fails { hematite.orm.Error } {
    hematite.orm.objects<User>()
        .filter(hematite.orm.col("age").ge(18i64))
        .exclude(hematite.orm.col("email").ends_with("@example.com"))
        .limit(20)
        .all()?
}
```

## Querysets

| Build | Run |
|---|---|
| `filter`, `exclude` | `all`, `first`, `get` |
| `order_by`, `reverse` | `count`, `exists` |
| `limit`, `offset`, `distinct` | `create`, `update`, `delete` |

`get` fails with `DoesNotExist` or `MultipleObjectsReturned`. `update` and
`delete` respect a limit or offset by selecting keys in a subquery; without
any filter they affect the whole table.

## Expressions

`eq`, `ne`, `lt`, `le`, `gt`, `ge`, `is_in`, `range`, `is_null`, `contains`,
`icontains`, `starts_with`, `ends_with`, `and`, `or` and `not`. Values are
always bound parameters. Comparing with a `.None` value uses `IS NULL`.

## Tables

`create_table<User>(.Sqlite)` renders `CREATE TABLE IF NOT EXISTS`. There is
no migration support.

Column types: `i32`, `i64`, `f64`, `bool`, `str`, `Vec<u8>` and `Option` of
these. Implement `ColumnType` for your own.

## Databases

Provide any `sql.Db` layer. SQLite is tested. The compiler also writes
PostgreSQL SQL, tested as text and not yet against a server.
