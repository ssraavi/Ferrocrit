# ferro.validation

Decodes untrusted input into typed structs, reports every problem at once and
describes the same rules as JSON Schema.

```blood
@derive(ferro.validation.Validate)
@ferro.validation.Validate(extra_forbid: true, str_strip_whitespace: true)
struct Signup {
    @ferro.validation.Validate(alias: "login", min_length: 2)
    user: str,
    @ferro.validation.Validate(ge: 18)
    age: Option<u8>,
    plan: str = "free",
}

let ctx = ferro.validation.Context.for_json("body")
let input = std.json.Value.parse(text)?
let signup = ferro.validation.parse_value<Signup>(input, mut ctx)?
```

When `parse_value` fails, `ctx.errors()` holds the located errors.

## Field settings

| Setting | Rule | Error code |
|---|---|---|
| `alias: "x"` | Also accept the key `x` | `duplicate_field` when both are sent |
| `min_length`, `max_length` | Characters, or list items | `too_short`, `too_long` |
| `gt`, `ge`, `lt`, `le` | Numeric bounds | `greater_than`, `greater_than_equal`, `less_than`, `less_than_equal` |
| `multiple_of` | Divisibility | `multiple_of` |
| `pattern: "^a"` | A regular expression that has to match somewhere; a wrong one does not compile | `string_pattern_mismatch` |
| `url: true` | An absolute `http` or `https` URL | `url_parsing` |
| `check: my_rule` | Your own function | Yours |
| `output: "x"` | Name in responses and their schema | |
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
| `check: my_rule` | Your own function, which sees the whole model |

Settings do not apply to nested models.

## Your own rules

```blood
fn check_period(period: Period, mut ctx: ferro.validation.Context) {
    if period.end < period.start {
        ctx.error("period_order", "the end is before the start")
    }
}

@derive(ferro.validation.Validate)
@ferro.validation.Validate(check: check_period)
struct Period { start: std.time.Date, end: std.time.Date }
```

The rule of a model runs only when all of its fields are valid.

## Types

Integers, floats, `bool`, `str`, `Option`, `Vec`, models, `Map<str, T>`,
`std.BTreeMap<str, T>`, tuples of two and three, `std.time.Date`,
`std.time.Timestamp`, `std.Uuid` and `decimal.Decimal`.

`to_json` writes any of them, under the `output` names. `std.json` ignores
those names.

## Coercion

Unless the model is strict, integers accept `"42"` and `3.0`, floats accept
numeric text, and booleans accept `0`, `1` and words such as `yes` and `off`.
Contexts from `Context.for_text` allow this even for strict models, because
query strings and paths carry only text.

## Your own types

Implement `Validate` by hand: `read` decodes or records an error and fails,
`schema` returns JSON Schema text, and `describe` stays empty unless the type
has properties.
