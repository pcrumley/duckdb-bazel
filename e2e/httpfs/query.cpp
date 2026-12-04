// Runs each argument as SQL and prints the result.
#include "duckdb.hpp"

#include <iostream>

int main(int argc, char **argv) {
	duckdb::DuckDB db(nullptr);
	duckdb::Connection connection(db);
	for (int i = 1; i < argc; i++) {
		auto result = connection.Query(argv[i]);
		if (result->HasError()) {
			std::cerr << result->GetError() << std::endl;
			return 1;
		}
		std::cout << result->ToString() << std::endl;
	}
	return 0;
}
