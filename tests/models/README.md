# Models

[Tear](https://github.com/anomalyco/tear) models of the notes application in
[`tests/notes`](../notes/main.blood). Each trial starts the real server on an
empty database and sends it generated requests over HTTP.

| Model | Checks |
|---|---|
| `notes` | Overlapping writes keep every note and vote they confirmed |
| `search` | Lookups, limits and offsets return exactly the rows they describe |
| `sample` | Values come back as they were sent |
| `pipeline` | One connection's requests are answered once each, in order |

```sh
blood build tests.notes.main -o build/notes
cd tests/models
npm ci
npm run test:tear -- --runs 100
```

It needs [Bun](https://bun.sh). A failure prints a command that replays it.
