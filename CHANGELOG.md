# Changelog

## 0.1.0

The first release, for Blood 0.0.30. It is experimental: read the
[limits](docs/STATUS.md#limits) first. [Install it](docs/INSTALL.md).

- **`ferro.core`:** typed routes and extractors, problem documents,
  middleware, WebSockets, event streams, jobs, static files, TLS and HTTP/2.
- **Sessions** in signed cookies, or in the database, where the server can end
  them: `start_session`.
- **Large uploads** in parts with the tus protocol, straight to a file:
  `receive_upload`.
- **`ferro.validation` and `ferro.openapi`:** decoding with every error
  listed, JSON Schema and OpenAPI 3.1 with Swagger UI and ReDoc.
- **`ferro.orm`:** querysets, relations, reports, transactions and migrations
  on SQLite, PostgreSQL, MySQL and MariaDB, and querysets on MongoDB.
- **Encrypted connections** to MySQL, MariaDB and MongoDB: `Config.security`.
- **`ferro.cache`, `ferro.config`, `ferro.cli`:** a cache, settings and a
  command line.

### If you used earlier commits

- Ferrocrit needs Blood 0.0.30.
- `serve_tls`, `serve_live` and `serve_http2` need `tls.Tls`. Provide
  `tls.awslc.Sys` and `tls.awslc.Live`, or `tls.Disabled` behind a proxy.
- `ferro.sqlite.Open` and `Memory` need `std.sys.Random`.
- `ferro.mysql.Open` and `ferro.mongo.Open` need `std.sys.Random`,
  `std.sys.TlsRoots` and `tls.Tls`.
- Checksums of migrations use SHA-256. A database that was migrated before
  reports its migrations as edited: recreate it, or update the checksums in
  `ferro_migrations`.
- `ferro.core` needs the capability `.Stdio`.
