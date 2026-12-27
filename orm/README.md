# ferro.orm

Django-style models and lazy querysets.

```blood
@derive(ferro.orm.Model)
@ferro.orm.Model(table: "users", ordering: "-created,id")
struct User {
    @ferro.orm.Model(primary_key: true, auto: true)
    id: i64 = 0,
    @ferro.orm.Model(unique: true)
    email: str,
    created: i64,
    age: Option<i64>,
}

fn adults() -> Vec<User> needs { ferro.orm.Backend }
    fails { ferro.orm.Error } {
    ferro.orm.objects<User>()
        .filter(ferro.orm.col("age").ge(18i64))
        .exclude(ferro.orm.col("email").ends_with("@example.com"))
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

## Relations

```blood
@derive(ferro.orm.Model)
@ferro.orm.Model(table: "posts", ordering: "id")
struct Post {
    @ferro.orm.Model(primary_key: true, auto: true)
    id: i64 = 0,
    @ferro.orm.Model(references: "users.id", on_delete: "cascade")
    author_id: i64,
    title: str,
}

let posts = ferro.orm.objects<Post>()
let pairs = ferro.orm.with_related<Post, User>(posts, "author_id")?
```

| Function | Result |
|---|---|
| `with_related`, `with_optional` | Rows with the row they refer to, in one query |
| `children_of` | The children of many rows, in one query |
| `join`, `join_children`, `left_join_children` | A queryset that can filter on both tables |
| `in_query`, `exists`, `subquery` | Conditions and values from another queryset |

`field<User>("email")` names a column of a joined table.

## Reports

```blood
let by_author = ferro.orm.join<Post, User>(posts, "author_id")
let report = by_author.select([
    ferro.orm.field<User>("email").named("email"),
    ferro.orm.count_rows().named("posts"),
])
let rows = report.rows<(str, i64)>()?
```

`select` groups by the terms that are no aggregates. Narrow the groups with
`having`. There are `count`, `count_distinct`, `sum`, `avg`, `min`, `max`,
`coalesce`, `lower` and `upper`, and with `over` also `row_number`, `rank`,
`dense_rank`, `lag` and `lead`.

## Many rows

| Call | Effect |
|---|---|
| `bulk_create(rows)` | Inserts all rows in few statements |
| `create_missing(rows)` | Skips rows that exist |
| `upsert(rows, ..)` | Updates rows that exist |
| `bulk_update(rows, ..)` | Changes many rows by key |
| `cursor(size)` | Reads a table in pieces, by key |

## Transactions

```blood
ferro.orm.atomic { tx =>
    provide { ferro.orm.InTx(tx) } {
        let user = ferro.orm.objects<User>().for_update().get(same)?
        ferro.orm.objects<User>().create(copy)?
    }
}?
```

A failure undoes the block. A nested `atomic` is a savepoint. `for_update` and
`for_share` lock rows on PostgreSQL and MySQL; SQLite has one writer anyway.

## Signals

Provide a `Listener` and then `Observed` after the backend. `on_change` runs
before and after every write of a queryset, and can refuse it beforehand.

## Tables and migrations

`create_tables([table_def<User>(), table_def<Post>()])` creates what is missing.
For a database that lives on, write migrations:

```blood
let history: Vec<ferro.orm.Migration> = [
    ferro.orm.Migration {
        version: 1,
        name: "create users",
        up: ["CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT)"],
        down: ["DROP TABLE users"],
    },
]
let done = ferro.orm.migrate(history)?
```

`migrate` remembers what has run and refuses a history that was edited.
`revert` runs `down`, and `missing_changes` suggests SQL. MySQL commits every
`CREATE` and `ALTER` at once, so a migration that fails there can stay half
done. [`ferro.cli`](../cli/README.md) has commands for all of this.

Column types: `i32`, `i64`, `f64`, `bool`, `str`, `Vec<u8>` and `Option` of
these. Implement `ColumnType` for your own.

## Databases

Querysets run on whichever `Backend` layer you provide:

| Layer | Use |
|---|---|
| [`ferro.sqlite.Open`](../sqlite/README.md) | A SQLite file |
| `ferro.sqlite.Memory` | SQLite in memory, for tests |
| [`ferro.mysql.Open`](../mysql/README.md) | MySQL 8 |
| `ferro.orm.OverSql` | Any `sql.Db` layer, such as `sql.pg` for PostgreSQL |

[`ferro.mongo`](../mongo/README.md) runs querysets on MongoDB with functions of
its own.
