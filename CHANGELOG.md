# Changelog

## Unreleased

The first release. [Status](docs/STATUS.md) lists what works and the limits.

### For users of earlier commits

- Ferrocrit needs Blood 0.0.30.
- `serve_tls`, `serve_live` and `serve_http2` need `tls.Tls`. Provide
  `tls.awslc.Sys` and `tls.awslc.Live`, or `tls.Disabled` behind a proxy.
- `ferro.sqlite.Open` and `Memory` need `std.sys.Random`.
- `ferro.mysql.Open` and `ferro.mongo.Open` need `std.sys.Random`,
  `std.sys.TlsRoots` and `tls.Tls`.
- Checksums of migrations use SHA-256. A database that was migrated before
  reports its migrations as edited: recreate it, or update the checksums in
  `ferro_migrations`.

### Added

- Encrypted connections to MySQL and MongoDB, with `Config.security`.
- Sessions in the database, which the server can end:
  `ferro.core.start_session`.
- Uploads larger than a request body, sent in parts with the tus protocol:
  `ferro.core.receive_upload`.
