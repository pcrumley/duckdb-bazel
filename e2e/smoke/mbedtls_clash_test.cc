// A program that has an mbedtls of its own next to DuckDB's. DuckDB vendors a copy of
// mbedtls, which the build renames (bazel/mbedtls_rename.h in the module), so the two do
// not collide: this must link, and DuckDB must go on using its own copy. The functions
// below stand in for the other mbedtls, under mbedtls's names, and fail the test when
// called.

#include <cstdlib>
#include <iostream>
#include <string>

#include "duckdb.hpp"

#define OTHER_MBEDTLS(name)                                                \
  extern "C" int name() {                                                  \
    std::cerr << "FAILED: DuckDB called the program's " #name "\n";        \
    std::abort();                                                          \
  }

OTHER_MBEDTLS(mbedtls_sha256_init)
OTHER_MBEDTLS(mbedtls_sha256_starts)
OTHER_MBEDTLS(mbedtls_sha256_update)
OTHER_MBEDTLS(mbedtls_sha256_finish)
OTHER_MBEDTLS(mbedtls_sha256_free)
OTHER_MBEDTLS(mbedtls_sha1_init)
OTHER_MBEDTLS(mbedtls_sha1_starts)
OTHER_MBEDTLS(mbedtls_sha1_update)
OTHER_MBEDTLS(mbedtls_sha1_finish)
OTHER_MBEDTLS(mbedtls_sha1_free)

namespace {

int failures = 0;

void Check(duckdb::Connection &con, const std::string &sql, const std::string &expected) {
  auto result = con.Query(sql);
  if (result->HasError()) {
    std::cerr << "FAILED: " << sql << "\n  " << result->GetError() << "\n";
    failures++;
    return;
  }
  std::string actual;
  for (auto &row : *result) {
    actual = row.GetBaseValue(0).ToString();
    break;
  }
  if (actual != expected) {
    std::cerr << "FAILED: " << sql << "\n  expected " << expected << ", got " << actual << "\n";
    failures++;
  }
}

}  // namespace

int main() {
  duckdb::DuckDB db(nullptr);
  duckdb::Connection con(db);
  // Both are computed with DuckDB's mbedtls.
  Check(con, "SELECT sha256('abc')", "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  Check(con, "SELECT sha1('abc')", "a9993e364706816aba3e25717850c26c9cd0d89d");
  return failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
