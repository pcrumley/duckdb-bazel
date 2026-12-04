load("@rules_cc//cc:cc_library.bzl", "cc_library")

cc_library(
    name = "httpfs",
    srcs = glob(
        ["src/**/*.cpp"],
        exclude = ["src/http/httpfs_client_wasm.cpp"],
    ),
    hdrs = glob(["src/include/**/*.hpp"]),
    implementation_deps = [
        "@boringssl//:crypto",
        "@boringssl//:ssl",
        "@curl",
        "@duckdb//:extension_sdk",
    ],
    includes = ["src/include"],
    local_defines = [
        "OVERRIDE_ENCRYPTION_UTILS=1",
        'EXT_VERSION_HTTPFS=\\"f71cfdb\\"',
    ],
    visibility = ["//visibility:public"],
    deps = ["@duckdb"],
    alwayslink = True,
)
