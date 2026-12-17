# duckdb-bazel

A native Bazel (bzlmod) build of [DuckDB](https://duckdb.org). It is not an official DuckDB
project. DuckDB 2.0.1 is in the
[Bazel Central Registry](https://registry.bazel.build/modules/duckdb) (BCR), published
from here. This repository is also a small Bazel registry of its own, for what the BCR does
not have:

| Module | Version | Where |
|---|---|---|
| `duckdb` | 2.0.1 | BCR and this registry |
| `duckdb` | 2.0.1.bcr.1: 2.0.1 with support for MinGW | this registry only, for now |
| `duckdb` | 1.5.6 | this registry only |
| `duckdb_httpfs` | 2.0.1 | this registry only, for now |

The core library, the shell, the shared library and the extensions listed below build
and pass a smoke test in CI on Linux x86_64, Linux arm64, macOS arm64 and Windows x86_64
(MSVC). DuckDB's own test suite passes in CI on the same four platforms (on Windows with
clang-cl).

## Use

In `MODULE.bazel`:

```starlark
bazel_dep(name = "duckdb", version = "2.0.1")
```

Then depend on `@duckdb` from a `cc_library`, `cc_binary` or `cc_test` and
`#include "duckdb.hpp"` (C++ API) or `"duckdb.h"` (C API).

For `duckdb` 2.0.1.bcr.1 or 1.5.6, or for `duckdb_httpfs`, add this registry after the BCR in `.bazelrc`. Bazel
takes each module version from the first registry that has it:

```
common --registry=https://bcr.bazel.build
common --registry=https://raw.githubusercontent.com/pcrumley/duckdb-bazel/main
```

Requires Bazel 7.2.1 or newer. The build leaves the C++ standard to your toolchain: DuckDB
2.0 needs C++17 or newer, which is the default of Bazel's own toolchains, and 1.5 needs
C++11.

DuckDB 1.x and 2.x have different compatibility levels. If modules in your build ask for
both, Bazel 7 reports an error. Bazel 8 and newer give them all 2.x, and warn only if your
root module is the one that asked for 1.x. Either way, choose one with
`single_version_override` in your root module.

Outside `-c opt`, DuckDB is built with its internal assertions on (`DUCKDB_FORCE_ASSERT`)
and is much slower: a failed assertion is then a DuckDB exception, not an abort of your
process. `-c opt` gets `NDEBUG`, as upstream's release build.

On Windows the build works with MSVC and clang-cl, and from 2.0.1.bcr.1 on with MinGW's GCC.
It passes GNU-style flags if the toolchain calls its compiler `mingw-gcc`, as Bazel's own
MinGW toolchain does, `gcc` or `clang`, and MSVC-style flags otherwise. CI runs the smoke
tests with MinGW, not DuckDB's test suite; `e2e/smoke/mingw.bazelrc` shows how to select it.
`duckdb_httpfs` is not tested with MinGW. With any of them `@duckdb` defines
`DUCKDB_STATIC_BUILD` for your targets, as static linking needs.

Upstream links its Windows binaries against the static C runtime (`/MT`). Bazel's
Windows toolchain uses the dynamic one (`/MD`) unless told otherwise, and DuckDB here
follows the toolchain, since a library has to use the same runtime as the code it is
linked into. For a `duckdb.exe` or `duckdb.dll` that does not need the Visual C++
runtime installed, build with `--features=static_link_msvcrt`.

DuckDB takes UTF-8 strings. MSVC encodes string literals in the system code page by
default, so if your code passes non-ASCII literals to DuckDB, compile it with `/utf-8`,
as upstream's own build does, for example with `copts = ["/utf-8"]` on those targets.

### Changes in DuckDB 2.0

- Linked extensions, `core_functions` included, are registered by a static initialiser in
  the library. A database opened before that runs, from a static initialiser of your
  own, has no extensions. Open databases from `main` onwards.
- The `json` and `icu` extensions are linked by default, as upstream links them into
  every build of 2.0.

### Extensions

DuckDB's in-tree extensions are linked into the library according to flags. The defaults
are the extensions upstream links into every build: `parquet` in 1.5, and `parquet`, `json`
and `icu` in 2.0.

| Extension | Flag | Default |
|---|---|---|
| `core_functions` | always linked | on |
| `parquet` | `--@duckdb//:parquet` | on |
| `json` | `--@duckdb//:json` | on in 2.0, off in 1.5 |
| `autocomplete` | `--@duckdb//:autocomplete` | off |
| `icu` | `--@duckdb//:icu` | on in 2.0, off in 1.5 |
| `tpch` | `--@duckdb//:tpch` | off |
| `tpcds` | `--@duckdb//:tpcds` | off |

When a query needs an extension that is not linked, DuckDB's error says to run
`INSTALL json; LOAD json;` or the like. In a default build that fails with HTTP 404,
because DuckDB publishes no extensions under this build's platform name (see
[Prebuilt extensions](#prebuilt-extensions)). Set the extension's flag instead. In 1.5
that is how to get `json`, and `icu` for time zones and collations.

For example, in `.bazelrc`:

```
build --@duckdb//:tpch=true
build --@duckdb//:parquet=false
```

These are flags of the build, so only whoever runs Bazel can set them: a library that
depends on `@duckdb` cannot ask for an extension in its own build files, and has to tell
its users which flags it needs. Extensions outside DuckDB's source tree are built from
source: see the next section.

### Extensions built from source

DuckDB 2.0 only. An extension that is not in DuckDB's source tree can be compiled in the
same build and linked into the program, with the same toolchain, headers and defines as
DuckDB. The two then cannot disagree about DuckDB's internal C++ interface, which is what
makes the published binaries unsafe in a build that is not DuckDB's own: see
[Prebuilt extensions](#prebuilt-extensions).

`httpfs`, for HTTP(S) and S3, is a module of its own. It is not in the BCR yet, so add this
registry to your `.bazelrc` as shown under [Use](#use):

```starlark
bazel_dep(name = "duckdb", version = "2.0.1")
bazel_dep(name = "duckdb_httpfs", version = "2.0.1")
```

```starlark
cc_binary(
    name = "app",
    srcs = ["app.cc"],
    deps = [
        "@duckdb",
        "@duckdb_httpfs",
    ],
)
```

Every database the program opens then has `httpfs` loaded, and `duckdb_extensions()`
shows it as `STATICALLY_LINKED`. The module's version is the DuckDB release it belongs to:
the extension has no version numbers of its own, and each DuckDB release names a commit of
it. Its sources are not patched. It uses the registry's `curl`, with BoringSSL for TLS,
which is that module's default; it is tested with BoringSSL only.

On an Intel Mac with Homebrew's OpenSSL linked into `/usr/local/include`, BoringSSL does
not compile with Bazel 7 or 8: Apple's clang finds Homebrew's `openssl/*.h` before
BoringSSL's own. Use Bazel 9, or `brew unlink openssl@3`. Apple Silicon is not affected,
since Homebrew is in `/opt/homebrew` there.

Two things to know about `httpfs` itself, which are the same in DuckDB's own builds. Its
`enable_server_cert_verification` setting is off by default, and with it off only the
default HTTP client, curl, checks the server's certificate: the `httplib` client does not.
And linking it makes DuckDB encrypt databases with the TLS library instead of its vendored
mbedtls.

For any other extension written against DuckDB's C++ interface, `duckdb_static_extension`
does the same:

```starlark
load("@duckdb//:extension.bzl", "duckdb_static_extension")

duckdb_static_extension(
    name = "my_extension",
    srcs = glob(["src/**/*.cpp", "src/include/**/*.hpp"]),
    extension_version = "1.0.0",
    includes = ["src/include"],
    implementation_deps = ["@some_library"],
)
```

The sources define the entry point as DuckDB's extensions do, with
`DUCKDB_CPP_EXTENSION_ENTRY(my_extension, loader)`, and can include DuckDB's internal
headers and those of the libraries it vendors. The target depends on `@duckdb`, the
static library, so it cannot be combined with `@duckdb//:duckdb_shared`. What the macro
does not do is provide the extension's own dependencies: an extension that needs a library
needs a Bazel build of that library.

### Prebuilt extensions

The extensions DuckDB publishes, which `INSTALL` and `LOAD` fetch, are refused by default.
They are compiled for DuckDB's own release binaries, and most use its internal C++
interface, so they work only in a build that is binary compatible with DuckDB's. That
depends on your toolchain, and DuckDB does not check it: it compares the DuckDB version and
a platform name such as `linux_amd64`. Loading an incompatible extension is undefined
behaviour: it can crash, return wrong results or corrupt memory and data.

DuckDB built from source with CMake does not refuse them either way. This build is
stricter because of who builds it: most people use DuckDB's release binaries, which the
extensions are made for, while everyone who depends on this module compiles DuckDB with
their own toolchain and flags, so a build that does not match is much more likely here.

So this build reports a platform name that no published extension has, such as
`linux_amd64_bazel`. `INSTALL` then finds nothing to download, and `LOAD` reports that the
extension is for another platform. (DuckDB's own `allow_unsigned_extensions` and
`allow_extensions_metadata_mismatch` settings, both off by default, together turn that check
off.) Prefer the flags above for the extensions they cover,
which are compiled with the rest of your build.

To allow them:

```
build --@duckdb//:prebuilt_extensions=true
```

The flag only takes effect in a build the module recognises as one of these, which are the
ones CI loads extensions into:

| Platform | Recognised build |
|---|---|
| Linux x86_64 and arm64 | glibc, and libstdc++ with its current `std::string` (GCC, or Clang without `-stdlib=libc++`) |
| macOS arm64 and x86_64 | Apple's Clang with its libc++ |
| Windows x86_64 | MSVC or clang-cl with Microsoft's standard library and the release runtime (`/MD` or `/MT`) |

and that has none of the following: a `DEBUG` define, a `STANDARD_VECTOR_SIZE` other than
the default, one of DuckDB's own defines that change its classes (`DUCKDB_NO_THREADS` and
the like), an address, thread or memory sanitizer, `-fno-rtti`, libstdc++'s debug mode
(`_GLIBCXX_DEBUG`), or a flag that changes `char`, `wchar_t` or `long double`
(`-funsigned-char`, `-fshort-wchar` and the like). Any other build goes on refusing them,
under a name that says why, such as `linux_amd64_libcxx`: `PRAGMA platform` shows it. The
checks are in `bazel/platform_name.hpp`.

Two flags that change the layout of types cannot be checked that way, `-fshort-enums` and
packed structures (`-fpack-struct`, `/Zp`). With the flag on, they stop the build with an
error.

Being recognised is necessary, not sufficient. The checks see DuckDB's own source files, so
they cannot see how your program is linked. In particular, do not load extensions into a
fully static Linux binary (`--features=fully_static_link`): nothing here can detect that.
CI loads a few extensions on each platform it tests, which is a sample and no proof.

Note that DuckDB 2.0 then also installs and loads known extensions by itself when a query
needs one, unless `autoinstall_known_extensions` and `autoload_known_extensions` are set to
`false`.

`--@duckdb//:custom_platform=<name>` sets the platform name yourself, for example to tell
apart extensions of your own. It takes letters, digits and underscores, and not a name
DuckDB publishes extensions under, such as `linux_amd64`: the flag above is the way to
those.

Extensions written against DuckDB's stable C API do not depend on binary compatibility in
this way, but DuckDB compares the platform name for them too, so they are refused as well.

If you depend on an extension and your build is not a recognised one, there are two sound
ways. One is to compile it in your build: see
[Extensions built from source](#extensions-built-from-source). The other is to build it as
a loadable extension with the toolchain and flags of your build, give your build a
platform name of its own with `--@duckdb//:custom_platform`, and serve the files yourself.
DuckDB's `custom_extension_repository` setting names where `INSTALL` fetches from, a
directory or a URL, and the files go in `<repository>/<DuckDB version>/<platform name>/`:

```sql
SET custom_extension_repository = 'https://extensions.example.com';
INSTALL my_extension;  -- .../v2.0.1/linux_amd64_mine/my_extension.duckdb_extension.gz
```

DuckDB loads only signed extensions unless `allow_unsigned_extensions` is set when the
database is opened, and yours will not have DuckDB's signature. This module does not build
loadable extensions for you, other than those of DuckDB's own tests.

### jemalloc

On Linux, DuckDB uses its vendored jemalloc for its own allocations, as upstream's builds
do. It is prefixed (`duckdb_je_*`) and does not replace `malloc` for the rest of your
process.

Upstream enables jemalloc only on 64-bit Linux with glibc. With another C library, such as
musl (Alpine Linux, and many static builds), or on a 32-bit platform, the build stops with
an error that tells you to turn jemalloc off. You can also turn it off if you simply prefer
the system allocator:

```
build --@duckdb//:jemalloc=false
```

On other operating systems the flag has no effect and the system allocator is used.

### Command-line shell

The `duckdb` shell is a target too, with the extensions your flags select:

```
bazel run -c opt @duckdb//tools/shell:duckdb
```

Nothing builds it unless you ask for it.

### Shared library

By default DuckDB is linked statically into your binaries. To link it dynamically,
depend on `@duckdb//:duckdb_shared` instead of `@duckdb`. A binary must not get both: it
would hold DuckDB twice. One that does fails to link, with two definitions of a symbol
whose name says so. A `cc_test` in Bazel's default dynamic mode on Linux does link, and
stops with a message when it starts.

The library itself is `@duckdb//:libduckdb`: `libduckdb.so`, `libduckdb.dylib` or
`duckdb.dll`, holding the core and the extensions your flags select.

### Other libraries in the same program

DuckDB vendors its dependencies, and upstream gives most of them names of their own
(`duckdb_re2`, `duckdb_zstd` and so on). Its mbedtls and fsst keep their usual names,
and a few functions of its jemalloc do. Linked statically, which is Bazel's default,
those would collide with another copy in your program, of the BCR's `mbedtls` module
say: the link fails with duplicate symbols or, worse, one copy silently serves both, and
DuckDB uses its mbedtls to encrypt databases. So the build here renames them, with a
`duckdb_` prefix (`bazel/mbedtls_rename.h` in the overlay, generated by
`tools/mbedtls_rename.py`). CI checks for DuckDB 2.0 on Linux and macOS that none is
left, and links a program that defines functions with mbedtls's names next to DuckDB.

The shared library also does not export the vendored mbedtls and fsst, as upstream's
does not.

What is left: one helper of DuckDB's ADBC driver, `SetError(AdbcError *, const
std::string &)`, which upstream defines outside any namespace. And with `tpch` or `tpcds`
linked, which are off by default, their data generators' global names, such as `seed` and
`verbose`, are in your program, or exported by the shared library. In DuckDB 1.5 the
`icu` extension, off by default there, has ICU 66's own names (`icu_66::` and the `_66`
functions); 2.0 renames them.

A few more names are outside any namespace but could only meet a copy of the same code.
Functions that take DuckDB's own types (`CanFetchValue`, `GetTableDescription` and the
like) cannot collide with yours. Inline code that the linker merges can: re2's
`LogMessage` and `LogMessageFatal` classes, and the `pcg_detail` namespace of the PCG
random number generator. If your program has an older re2 with those classes, or another
version of PCG, one copy serves both.

### Optimisation

Build with `-c opt` for anything but development: that is the equivalent of upstream's
release build, and several times faster at run time than Bazel's default mode. As
upstream does, the build then compiles DuckDB with `-O3` on GCC and Clang, in place of
the `-O2` Bazel's toolchains use. Your own targets are not affected.

### Tests

DuckDB's own test suite is a target too: its C++ API tests and SQL logic tests, about
8,500 test cases in DuckDB 2.0, run as 16 shards.

```
bazel test -c opt @duckdb//:unittest
```

It tests the library as your flags configure it, and skips tests that need an extension
that is not linked. Use `-c opt`: an unoptimised DuckDB runs its debug checks and takes
several times longer. Upstream's slow tests are left out, as its runner leaves them out
by default too.

Some tests load an extension at run time. For those the build produces the small test
extensions under `test/extension/` as loadable modules, each with its own copy of DuckDB
linked in, as upstream builds them by default. They add about 300 MB to the build.

Bazel gives a test its data as symbolic links, which a few of DuckDB's tests cannot work
through. The test's entry point replaces the files those tests use, about 5 MB, with real
copies before it starts.

On Windows, add `--enable_runfiles`: the suite reads its test files from a runfiles
directory, which Bazel only creates there when asked, and which needs permission to
create symbolic links (administrator rights or Developer Mode).

Upstream builds and tests DuckDB 2.0 on Windows with clang-cl, not with MSVC's own
compiler, so clang-cl is the compiler to prefer; `e2e/smoke/.bazelrc` shows how to select
it (`--config=clang-cl`). CI here runs the suite with both. With MSVC one of DuckDB's
tests fails, `test/sql/function/timestamp/date_trunc_fixed_overflow.test`:
`date_trunc('hour', ...)` of a timestamp next to the smallest one returns a timestamp
far in the future where it should report that the date is out of range. That is a wrong
answer, not a crash, so other overflow checks may behave the same way with MSVC.

### Build time

A first build of DuckDB with every extension takes about five minutes on 16 cores. Like
upstream, it compiles most source directories as one unit each.
Bazel caches the result, but CI and fresh checkouts pay it again unless you use
`--disk_cache` or a remote cache.

## Layout

```
bazel_registry.json          marks this repository as a registry
modules/duckdb/
  metadata.json
  README.md                  what a user of the registry needs to know about the module
  2.0.1/
    source.json              upstream tarball, plus a hash for each overlay file
    MODULE.bazel
    presubmit.yml            BCR CI configuration
    overlay/                 files added on top of the upstream source
      MODULE.bazel           copy of ../MODULE.bazel
      BUILD.bazel            the build itself
      unity.bzl              macro that compiles a source directory as one unit
      windows.bzl            chooses flags on Windows by the compiler, MSVC-style or GNU-style
      platform_name.bzl      checks the name given to --@duckdb//:custom_platform
      include_paths.bzl      duckdb_cc_library: a cc_library whose include paths are -I
      extension.bzl          duckdb_static_extension: an extension built from source
      bazel/                 sources the build adds: the platform name, the build checks,
                             the mbedtls rename, the entry point of upstream's test runner
      bazel/test_module/     module the BCR presubmit tests DuckDB with
      loadable_extension.bzl macro that builds a loadable extension, for the tests
      tools/shell/           package of the command-line shell
      generated/             stand-ins for files upstream's CMake generates (1.5 only)
modules/duckdb_httpfs/       the httpfs extension, built with duckdb_static_extension;
                             the same layout, with its test in bazel/test_module
e2e/smoke/                   consumer workspace that resolves duckdb from this checkout
tools/update_integrity.py    syncs overlay/MODULE.bazel and the hashes in source.json
tools/bump_version.py        adds a DuckDB version, starting from an existing one
tools/presubmit_tree.py      lays out a version's source tree as a registry does
tools/presubmit_flags.py     prints the Bazel flags presubmit.yml gives on this platform
tools/check_prebuilt_extensions.py  loads DuckDB's published extensions into a shell
tools/mbedtls_rename.py      generates bazel/mbedtls_rename.h from DuckDB's source
tools/prune_caches.py        deletes a branch's superseded CI caches
```

## Develop

After any change under `modules/`, refresh the overlay hashes:

```
tools/update_integrity.py          # --check to verify only
```

Then build and test from the consumer workspace. Bazel caches registry files for the
lifetime of its server, so restart it first or it keeps using the previous overlay:

```
cd e2e/smoke
bazel shutdown
bazel test //...
```

To see what the BCR presubmit will see, lay out a version's tree and run its test module
with the flags its `presubmit.yml` gives, and no others:

```
tools/presubmit_tree.py 2.0.1 /tmp/duckdb-2.0.1
cd /tmp/duckdb-2.0.1/bazel/test_module
bazel test //... $(/path/to/duckdb-bazel/tools/presubmit_flags.py duckdb 2.0.1)
```

The presubmit also builds the public targets, from a module that depends on `duckdb` and
on nothing else. That is not the same build as from the test module: with Bazel 7 such a
module gets Bazel's built-in C++ toolchain, which compiles C++14 unless told otherwise. So
build them that way too:

```
mkdir /tmp/verify && cd /tmp/verify
echo 'bazel_dep(name = "duckdb", version = "2.0.1")' > MODULE.bazel
bazel build @duckdb//:duckdb @duckdb//:libduckdb @duckdb//tools/shell:duckdb \
  $(/path/to/duckdb-bazel/tools/presubmit_flags.py duckdb 2.0.1) \
  --registry=file:///path/to/duckdb-bazel --registry=https://bcr.bazel.build
```

For the `duckdb_httpfs` module, add `--module duckdb_httpfs`. Its test module takes
`duckdb` from a registry, so name this one first:

```
tools/presubmit_tree.py 2.0.1 /tmp/httpfs --module duckdb_httpfs
cd /tmp/httpfs/bazel/test_module
bazel test //... --registry=file:///path/to/duckdb-bazel --registry=https://bcr.bazel.build
```

The "BCR presubmit" workflow does all of this on Linux, macOS and Windows with Bazel 7, 8
and 9.
Start it by hand from the Actions tab; each job is a clean build of 5 to 15 minutes.

The workspace's `.bazelrc` sets a disk cache in `~/.cache/duckdb-bazel-disk-cache`, so
only the first build pays the full compile.

### Add a DuckDB version

A weekly workflow, "DuckDB release check", opens an issue for each DuckDB release that is not
packaged here, with the command that adds it:

```
tools/bump_version.py 2.0.1 2.0.2
```

It copies the first version's files, points them at the new release and, if that version is
the one the examples here and the smoke workspace use, moves those to the new one. The
overlay may need changes for the new sources, so build and test as above. Then update by
hand what the script leaves alone:

- the table at the top of this file, the other version numbers in it, and
  `modules/duckdb/README.md`
- the versions named in `.github/workflows`
- `duckdb_httpfs`, which needs a version of its own for each DuckDB release

A new version reaches the BCR only through a pull request there. Until that is merged, it
is available from this registry only.

## Licence

MIT, see [LICENSE](LICENSE). DuckDB itself is also MIT licensed.
