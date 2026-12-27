# ferrocrit.openapi

Builds OpenAPI 3.1 documents and the Swagger UI and ReDoc pages. Applications
normally use it through `ferrocrit.core`, which serves the results.

```blood
let document = ferrocrit.openapi.Document.new(
    ferrocrit.openapi.Info { title: "Todos", version: "1.0.0" },
)
document.add(ferrocrit.openapi.Operation {
    method: "get",
    path: "/health",
    id: "health",
})
let json = document.to_json()?
```

`to_json` fails when two operations share a route or an id. Schemas come from
`ferrocrit.validation`; describe them against `document.registry` so that each
model appears once under `components.schemas`.

The pages load their scripts from jsDelivr.
