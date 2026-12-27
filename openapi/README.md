# ferro.openapi

Builds OpenAPI 3.1 documents and the Swagger UI and ReDoc pages. Applications
normally use it through `ferro.core`, which serves the results.

```blood
let document = ferro.openapi.Document.new(
    ferro.openapi.Info { title: "Todos", version: "1.0.0" },
)
document.add(ferro.openapi.Operation {
    method: "get",
    path: "/health",
    id: "health",
})
let json = document.to_json()?
```

`to_json` fails when two operations share a route or an id. Schemas come from
`ferro.validation`; describe them against `document.registry` so that each
model appears once under `components.schemas`.

It also fails when two models of different packages would share a schema name,
when an example is not valid JSON, and when an operation uses a security scheme
that `add_scheme` has not described.

| Field of `Operation` | Meaning |
|---|---|
| `responses` | Further answers, each with a status and optional content |
| `security` | Schemes of which any one is enough |
| `deprecated`, `description` | Shown by the pages |

`Content.examples` holds named examples as JSON text.

The pages load their scripts from jsDelivr.
