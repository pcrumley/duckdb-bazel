// Runs each argument as SQL. Prints the first value of the last result, or the error.
#include <iostream>
#include <string>

#include "duckdb.hpp"

int main(int argc, char **argv) {
  duckdb::DuckDB db(nullptr);
  duckdb::Connection con(db);
  std::string last;
  for (int i = 1; i < argc; i++) {
    auto result = con.Query(argv[i]);
    if (result->HasError()) {
      std::cerr << result->GetError() << "\n";
      return 1;
    }
    for (auto &row : *result) {
      last = row.GetBaseValue(0).ToString();
      break;
    }
  }
  std::cout << last << "\n";
  return 0;
}
