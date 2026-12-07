# duckdb_httpfs

DuckDB's [`httpfs` extension](https://github.com/duckdb/duckdb-httpfs), for reading and
writing over HTTP(S) and S3, built from source as part of a Bazel build. It is maintained
by the community, not by the DuckDB project, and goes with the `duckdb` module.

- Documentation: <https://github.com/pcrumley/duckdb-bazel#extensions-built-from-source>
- Problems with the build: <https://github.com/pcrumley/duckdb-bazel/issues>

## Use

```starlark
bazel_dep(name = "duckdb", version = "2.0.1")
bazel_dep(name = "duckdb_httpfs", version = "2.0.1")
```

Depend on `@duckdb` and `@duckdb_httpfs`. Every database the program opens then has
`httpfs` loaded; there is nothing to `INSTALL` or `LOAD`.

## Versions

The extension has no version numbers of its own: each DuckDB release names a commit of it.
A version of this module is that commit for the DuckDB release of the same number, and
depends on that version of `duckdb`.

## Why from source

The `httpfs` that DuckDB publishes is compiled for DuckDB's release binaries and uses
DuckDB's internal C++ interface, so the `duckdb` module refuses it by default. Here it is
compiled by the same toolchain, with the same DuckDB headers and defines, as the DuckDB it
is linked into. Its sources are not patched.

## Dependencies

The registry's `curl`, and BoringSSL for TLS, which is `curl`'s default there. The module
is tested with BoringSSL only.
