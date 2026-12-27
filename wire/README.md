# ferro.wire

What the drivers `ferro.mysql` and `ferro.mongo` share. Applications do not need
it.

| Type | Use |
|---|---|
| `Stream` | A TCP connection with a buffer and a time limit |
| `Reader` | Reads numbers, text and bytes, and never past the end |
| `Pool` | Lends out connections and limits how many are open |
