// Chooses the platform name DuckDB reports. DuckDB loads an extension if it was built for
// the same DuckDB version and platform name, and cannot tell that, say, its std::string has
// another layout. Under a name that none of the extensions DuckDB publishes has, it refuses
// them rather than run into undefined behaviour.
//
// Only a build with --@duckdb//:prebuilt_extensions=true that is none of the cases below
// reports DuckDB's own name. --@duckdb//:custom_platform overrides all of this. Include this
// before any of DuckDB's headers.

#pragma once

// Any standard header: defines the standard library's own configuration macros.
#include <string>

#ifndef DUCKDB_CUSTOM_PLATFORM

#if defined(DEBUG)
// Some of DuckDB's classes have extra members.
#define DUCKDB_BAZEL_PLATFORM_SUFFIX debug
#elif defined(STANDARD_VECTOR_SIZE) && STANDARD_VECTOR_SIZE != 2048
#define DUCKDB_BAZEL_PLATFORM_SUFFIX vector_size
#elif defined(_LIBCPP_VERSION) && defined(__linux__) && !defined(__ANDROID__)
// DuckDB's releases use libstdc++ on Linux.
#define DUCKDB_BAZEL_PLATFORM_SUFFIX libcxx
#elif defined(_LIBCPP_ABI_VERSION) && _LIBCPP_ABI_VERSION != 1
#define DUCKDB_BAZEL_PLATFORM_SUFFIX libcxx_abi
#elif defined(_GLIBCXX_DEBUG)
#define DUCKDB_BAZEL_PLATFORM_SUFFIX libstdcxx_debug
#elif defined(_MSC_VER) && (defined(_DEBUG) || (defined(_ITERATOR_DEBUG_LEVEL) && _ITERATOR_DEBUG_LEVEL != 0))
#define DUCKDB_BAZEL_PLATFORM_SUFFIX debug_runtime
#elif !defined(DUCKDB_BAZEL_PREBUILT_EXTENSIONS)
// Not known to be incompatible, but not known to be compatible either.
#define DUCKDB_BAZEL_PLATFORM_SUFFIX bazel
#endif

#ifdef DUCKDB_BAZEL_PLATFORM_SUFFIX

#if defined(_WIN32)
#define DUCKDB_BAZEL_OS windows_
#elif defined(__APPLE__)
#define DUCKDB_BAZEL_OS osx_
#elif defined(__linux__)
// With the underscore, because compilers may define linux itself as a macro.
#define DUCKDB_BAZEL_OS linux_
#else
#define DUCKDB_BAZEL_OS other_
#endif

#if defined(__aarch64__) || defined(_M_ARM64)
#define DUCKDB_BAZEL_ARCH arm64
#elif defined(__x86_64__) || defined(_M_X64)
#define DUCKDB_BAZEL_ARCH amd64
#else
#define DUCKDB_BAZEL_ARCH other
#endif

#define DUCKDB_BAZEL_JOIN_IMPL(os, arch, reason) os##arch##_##reason
#define DUCKDB_BAZEL_JOIN(os, arch, reason)      DUCKDB_BAZEL_JOIN_IMPL(os, arch, reason)
#define DUCKDB_CUSTOM_PLATFORM DUCKDB_BAZEL_JOIN(DUCKDB_BAZEL_OS, DUCKDB_BAZEL_ARCH, DUCKDB_BAZEL_PLATFORM_SUFFIX)

#endif // DUCKDB_BAZEL_PLATFORM_SUFFIX

#endif // DUCKDB_CUSTOM_PLATFORM
