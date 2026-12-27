# ferrocrit.validation

Decodes untrusted input into typed structs, reports every problem at once and
describes the same rules as JSON Schema.

```blood
@derive(ferrocrit.validation.Validate)
@ferrocrit.validation.Validate(extra_forbid: true, str_strip_whitespace: true)
struct Signup {
    @ferrocrit.validation.Validate(alias: "login", min_length: 2)
    user: str,
    @ferrocrit.validation.Validate(ge: 18)
    age: Option<u8>,
    plan: str = "free",
}

let ctx = ferrocrit.validation.Context.for_json("body")
let input = std.json.Value.parse(text)?
let signup = ferrocrit.validation.parse_value<Signup>(input, mut ctx)?
```

When `parse_value` fails, `ctx.errors()` holds the located errors.

## Field settings

| Setting | Rule | Error code |
|---|---|---|
| `alias: "x"` | Also accept the key `x` | `duplicate_field` when both are sent |
| `min_length`, `max_length` | Characters, or list items | `too_short`, `too_long` |
| `gt`, `ge`, `lt`, `le` | Numeric bounds | `greater_than`, `greater_than_equal`, `less_than`, `less_than_equal` |
| `multiple_of` | Divisibility | `multiple_of` |
| `email: true` | One `@`, a dot in the domain, no whitespace | `invalid_email` |

A field is optional when its type is `Option` or it has a default. Bounds are
integers; write them without `_` separators.

## Model settings

| Setting | Effect |
|---|---|
| `strict` | No coercion: `"1"` is not an integer |
| `extra_forbid` | Unknown keys are `extra_forbidden` |
| `str_strip_whitespace` | Trim ASCII whitespace from strings |
| `str_to_lower`, `str_to_upper` | Change the case of strings |

Settings do not apply to nested models.

## Coercion

Unless the model is strict, integers accept `"42"` and `3.0`, floats accept
numeric text, and booleans accept `0`, `1` and words such as `yes` and `off`.
Contexts from `Context.for_text` allow this even for strict models, because
query strings and paths carry only text.

## Your own types

Implement `Validate` by hand: `read` decodes or records an error and fails,
`schema` returns JSON Schema text, and `describe` stays empty unless the type
has properties.
