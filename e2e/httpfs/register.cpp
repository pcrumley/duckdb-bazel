// Registers httpfs with DuckDB before main, as upstream's generated loader does for the
// extensions it links.
#include "duckdb_static_extension.h"

extern "C" void httpfs_duckdb_cpp_init(void *loader);

extern "C" int32_t duckdb_extension_httpfs_describe(duckdb_extension_descriptor *descriptor) {
	if (descriptor->version < 1) {
		descriptor->set_error(descriptor, "extension httpfs needs descriptor layout 1");
		return 1;
	}
	descriptor->version = 1;
	descriptor->name = "httpfs";
	descriptor->extension_version = "f71cfdb";
	descriptor->api_version = "v2.0.1";
	descriptor->entry_cpp = (void (*)(void))httpfs_duckdb_cpp_init;
	return 0;
}

namespace {
struct Register {
	Register() {
		duckdb_register_static_extension(duckdb_extension_httpfs_describe);
	}
};
const Register register_httpfs;
} // namespace
