#!/usr/bin/env python3
"""Load DuckDB's prebuilt extensions into a DuckDB shell built here.

    tools/check_prebuilt_extensions.py <path to the duckdb shell>

Installs a few extensions from DuckDB's servers, loads each and runs a query with it. They
are compiled by others, with other flags, against DuckDB's internal C++ interface, so this
fails if our build is not binary compatible with theirs.

A download that fails, after retries, is a warning and the extension is skipped: that
says nothing about compatibility. Anything else that goes wrong is a failure, and so is
skipping them all.

This runs native code from DuckDB and from the authors of a community extension. DuckDB
checks its signature.
"""

import argparse
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

# Extension, repository, query, and the output expected. The queries use no network.
EXTENSIONS = [
    (
        "httpfs",
        "core",
        "CREATE SECRET s (TYPE s3, KEY_ID 'id', SECRET 'secret'); SELECT count(*) FROM duckdb_secrets();",
        "1",
    ),
    (
        "spatial",
        "core",
        "SELECT ST_Area(ST_GeomFromText('POLYGON((0 0, 0 2, 2 2, 2 0, 0 0))'));",
        "4.0",
    ),
    ("splink_udfs", "community", "SELECT soundex('Jurgen');", "J625"),
]

DOWNLOAD_ATTEMPTS = 3
FOOTER_SIZE = 512
FIELD_SIZE = 32
ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;]*m")


def abi_type(extension: pathlib.Path) -> str:
    """The ABI type from the extension's metadata: the fifth field from its end."""
    footer = extension.read_bytes()[-FOOTER_SIZE:]
    # Eight fields stored last one first, then the signature. The first is "4", then the
    # platform, the DuckDB version, the extension version and the ABI type.
    field = footer[3 * FIELD_SIZE : 4 * FIELD_SIZE]
    return field.rstrip(b"\0").decode(errors="replace")


class Shell:
    def __init__(self, path: pathlib.Path, home: pathlib.Path):
        self.path = path
        # Where DuckDB keeps the extensions it installs.
        self.home = home

    def run(self, sql: str) -> subprocess.CompletedProcess:
        result = subprocess.run(
            [str(self.path), "-no-init", "-bail", "-csv", "-noheader", "-c", sql],
            env=os.environ | {"HOME": str(self.home), "USERPROFILE": str(self.home)},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
        )
        # The shell may colour its output even when that is not a terminal.
        result.stdout = ANSI_ESCAPE.sub("", result.stdout)
        result.stderr = ANSI_ESCAPE.sub("", result.stderr)
        return result


def describe(result: subprocess.CompletedProcess) -> str:
    return f"exit code {result.returncode}\n{result.stdout}{result.stderr}".rstrip()


def install(shell: Shell, name: str, repository: str) -> tuple[str, str]:
    """Returns "installed", "skipped" or "failed", and the shell's output."""
    for attempt in range(DOWNLOAD_ATTEMPTS):
        if attempt:
            time.sleep(10 * attempt)
        result = shell.run(f"INSTALL {name} FROM {repository};")
        if result.returncode == 0:
            return "installed", ""
        # Anything but DuckDB's own report of a failed download, a crash or an extension
        # it rejects say, is a failure. A crash has a negative exit code, or a large one
        # on Windows.
        if result.returncode != 1 or "Failed to download extension" not in result.stderr:
            return "failed", describe(result)
    return "skipped", describe(result)


def check(shell: Shell, name: str, repository: str, query: str, expected: str) -> str:
    status, output = install(shell, name, repository)
    if status == "skipped":
        print(f"::warning::{name}: could not be downloaded, not tested")
        print(output)
        return status
    if status == "failed":
        print(f"::error::{name}: INSTALL failed")
        print(output)
        return status

    for file in shell.home.rglob(f"{name}.duckdb_extension"):
        abi = abi_type(file)
        # One built on the stable C API would load into nearly any build.
        if abi != "CPP":
            print(f"::error::{name}: has ABI type {abi!r}, so it does not test the C++ ABI; use another extension")
            return "failed"
        break
    else:
        print(f"::error::{name}: not found in {shell.home} after INSTALL")
        return "failed"

    result = shell.run(f"LOAD {name}; {query}")
    # Statements before the last one, CREATE SECRET say, may print a line too.
    answer = (result.stdout.splitlines() or [""])[-1]
    if result.returncode != 0 or answer != expected:
        print(f"::error::{name}: LOAD or its query failed, expected {expected!r}")
        print(describe(result))
        return "failed"
    print(f"{name} ({repository}): loaded, query returned {expected}")
    return "passed"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("shell", type=pathlib.Path, help="the duckdb shell to test")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        shell = Shell(args.shell.resolve(), pathlib.Path(directory).resolve())
        version = shell.run("SELECT library_version FROM pragma_version();")
        platform = shell.run("PRAGMA platform;")
        if version.returncode != 0 or platform.returncode != 0:
            print(f"::error::the shell does not run\n{describe(version)}\n{describe(platform)}")
            return 1
        print(f"DuckDB {version.stdout.strip()}, {platform.stdout.strip()}", flush=True)
        results = [check(shell, *extension) for extension in EXTENSIONS]

    if "failed" in results:
        return 1
    if "passed" not in results:
        print("::error::no extension could be downloaded, so nothing was tested")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
