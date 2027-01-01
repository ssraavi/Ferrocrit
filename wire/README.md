# ferro.wire

What the drivers `ferro.mysql` and `ferro.mongo` share. Applications do not need
it.

| Type | Use |
|---|---|
| `Stream` | A TCP connection with a buffer, a time limit and optional TLS |
| `Security` | How to protect a connection: plain, or TLS with which authorities |
| `Reader` | Reads numbers, text and bytes, and never past the end |
| `Pool` | Lends out connections and limits how many are open |
