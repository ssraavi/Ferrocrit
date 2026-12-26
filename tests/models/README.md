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

## Known bugs

`search` skips these, and `--masks run` makes it fail on them:

- `page-above-i64`: a limit or offset above 9,223,372,036,854,775,807 is
  answered with 500.
- `first-ignores-limit-zero`: `limit(0).first()` returns a row.
- `icontains-stops-at-nul`: `icontains` ignores everything from a NUL
  character on, so a needle that starts with one matches every row.
