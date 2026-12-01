/* Compiled into a program once with @duckdb and once with @duckdb//:duckdb_shared. A
 * program that depends on both would hold DuckDB twice, once linked statically and once
 * in the shared library; it gets two definitions of this name and does not link. */
int duckdb_is_linked_twice__depend_on_duckdb_or_on_duckdb_shared_but_not_both = 0;
