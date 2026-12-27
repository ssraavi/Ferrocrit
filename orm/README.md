# ferrocrit.orm

Django-style models and lazy querysets.

```blood
@derive(ferrocrit.orm.Model)
@ferrocrit.orm.Model(table: "users", ordering: "-created,id")
struct User {
    @ferrocrit.orm.Model(primary_key: true, auto: true)
    id: i64 = 0,
    @ferrocrit.orm.Model(unique: true)
    email: str,
    created: i64,
    age: Option<i64>,
}

fn adults() -> Vec<User> needs { ferrocrit.orm.Backend }
    fails { ferrocrit.orm.Error } {
    ferrocrit.orm.objects<User>()
        .filter(ferrocrit.orm.col("age").ge(18i64))
        .exclude(ferrocrit.orm.col("email").ends_with("@example.com"))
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

Querysets run on whichever `Backend` layer you provide:

| Layer | Use |
|---|---|
| [`ferrocrit.sqlite.Open`](../sqlite/README.md) | A SQLite file |
| `ferrocrit.sqlite.Memory` | SQLite in memory, for tests |
| `ferrocrit.orm.OverSql` | Any `sql.Db` layer, such as `sql.pg` |

`OverSql` also takes part in a `sql.tx`, through `sql.InTx`. The compiler
writes PostgreSQL SQL, tested as text and not yet against a server.
