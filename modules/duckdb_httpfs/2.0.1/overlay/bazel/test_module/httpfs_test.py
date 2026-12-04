"""Reads a file over HTTP and HTTPS with a DuckDB that has httpfs linked in.

The servers run in this process, on this machine. The HTTPS one has a certificate made
for this test, which DuckDB is told to trust in one query and not in the next.
"""

import functools
import http.server
import pathlib
import ssl
import subprocess
import sys
import tempfile
import threading

from python.runfiles import runfiles

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def serve(directory, certificate=None, key=None):
    handler = functools.partial(QuietHandler, directory=directory)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    if certificate:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certificate, key)
        server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_address[1]


def main():
    files = runfiles.Create()
    query, certificate, key = [files.Rlocation(path) for path in sys.argv[1:4]]
    failures = []

    def check(name, statements, expected=None, error=None):
        done = subprocess.run([query] + statements, capture_output=True, text=True, timeout=120)
        if error is not None:
            ok = done.returncode != 0 and error in done.stderr.lower()
            wanted = f"an error with \"{error}\""
        else:
            ok = done.returncode == 0 and done.stdout.strip() == expected
            wanted = expected
        print(("ok      " if ok else "FAILED  ") + name)
        if not ok:
            failures.append(name)
            print(f"  wanted {wanted}\n  stdout: {done.stdout.strip()}\n  stderr: {done.stderr.strip()}")

    with tempfile.TemporaryDirectory() as directory:
        (pathlib.Path(directory) / "x.csv").write_text("a,b\n1,hello\n2,world\n")
        http_url = f"http://127.0.0.1:{serve(directory)}/x.csv"
        https_url = f"https://127.0.0.1:{serve(directory, certificate, key)}/x.csv"
        trust = f"SET ca_cert_file = '{pathlib.Path(certificate).as_posix()}'"

        check(
            "httpfs is linked in",
            ["SELECT install_mode FROM duckdb_extensions() WHERE extension_name = 'httpfs' AND loaded"],
            expected="STATICALLY_LINKED",
        )
        for client in ["curl", "httplib"]:
            use = f"SET httpfs_client_implementation = '{client}'"
            # Off by default in httpfs, where only the curl client checks regardless.
            verify = "SET enable_server_cert_verification = true"
            read = "SELECT sum(a) FROM read_csv('%s')"
            check(f"{client}: HTTP", [use, read % http_url], expected="3")
            check(f"{client}: HTTPS, certificate trusted", [use, verify, trust, read % https_url], expected="3")
            check(f"{client}: HTTPS, certificate not trusted", [use, verify, read % https_url], error="ssl")

        database = (pathlib.Path(directory) / "encrypted.db").as_posix()
        check(
            "an encrypted database",
            [
                f"ATTACH '{database}' AS a (ENCRYPTION_KEY 'right')",
                "CREATE TABLE a.t AS SELECT range AS i FROM range(100000)",
                "DETACH a",
                f"ATTACH '{database}' AS b (ENCRYPTION_KEY 'right')",
                "SELECT sum(i) FROM b.t",
            ],
            expected="4999950000",
        )
        check(
            "an encrypted database, wrong key",
            [f"ATTACH '{database}' AS c (ENCRYPTION_KEY 'wrong')"],
            error="wrong encryption key",
        )

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
