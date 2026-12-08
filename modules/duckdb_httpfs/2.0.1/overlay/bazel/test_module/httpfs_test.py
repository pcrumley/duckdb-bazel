"""Reads a file over HTTP and HTTPS with a DuckDB that has httpfs linked in.

The servers run in this process, on this machine. The HTTPS one has a certificate made
for this test, which DuckDB is told to trust in one query and not in the next. The S3
one serves a bucket to requests signed with one key, and checks the signatures as AWS
does (Signature Version 4).
"""

import functools
import hashlib
import hmac
import http.server
import pathlib
import ssl
import subprocess
import sys
import tempfile
import threading
import urllib.parse

from python.runfiles import runfiles

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


S3_KEY_ID = "test-key-id"
S3_SECRET = "test-secret"
S3_REGION = "us-east-1"


def sign(key, message):
    return hmac.new(key, message.encode(), hashlib.sha256).digest()


class S3Handler(QuietHandler):
    """Serves the directory as the bucket "bucket", to correctly signed requests only."""

    def signature_is_valid(self):
        authorization = self.headers.get("Authorization", "")
        scheme, _, fields = authorization.partition(" ")
        fields = dict(field.strip().split("=", 1) for field in fields.split(",") if "=" in field)
        try:
            key_id, date, region, service, _ = fields["Credential"].split("/")
            signed_headers = fields["SignedHeaders"]
        except (KeyError, ValueError):
            return False
        if scheme != "AWS4-HMAC-SHA256" or key_id != S3_KEY_ID or region != S3_REGION:
            return False
        url = urllib.parse.urlsplit(self.path)
        query = sorted(urllib.parse.parse_qsl(url.query, keep_blank_values=True))
        canonical_request = "\n".join([
            self.command,
            url.path,
            "&".join(f"{urllib.parse.quote(k, safe='')}={urllib.parse.quote(v, safe='')}" for k, v in query),
            "".join(f"{name}:{self.headers[name].strip()}\n" for name in signed_headers.split(";")),
            signed_headers,
            self.headers["x-amz-content-sha256"],
        ])
        string_to_sign = "\n".join([
            "AWS4-HMAC-SHA256",
            self.headers["x-amz-date"],
            f"{date}/{region}/{service}/aws4_request",
            hashlib.sha256(canonical_request.encode()).hexdigest(),
        ])
        key = ("AWS4" + S3_SECRET).encode()
        for part in [date, region, service, "aws4_request"]:
            key = sign(key, part)
        return hmac.compare_digest(sign(key, string_to_sign).hex(), fields.get("Signature", ""))

    def answer(self, method):
        if not self.signature_is_valid():
            self.send_error(403, "SignatureDoesNotMatch")
            return
        if not self.path.startswith("/bucket/"):
            self.send_error(404, "NoSuchBucket")
            return
        self.path = self.path[len("/bucket"):]
        method()

    def do_GET(self):
        self.answer(super().do_GET)

    def do_HEAD(self):
        self.answer(super().do_HEAD)


class QuietServer(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        # A client that refuses the certificate drops the connection, as it should.
        pass


def serve(directory, certificate=None, key=None, handler_class=QuietHandler):
    handler = functools.partial(handler_class, directory=directory)
    server = QuietServer(("127.0.0.1", 0), handler)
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

        s3_port = serve(directory, handler_class=S3Handler)
        for secret, result in [(S3_SECRET, {"expected": "3"}), ("another-secret", {"error": "403"})]:
            check(
                "S3: signed with " + ("the right secret" if secret == S3_SECRET else "a wrong secret"),
                [
                    f"CREATE SECRET (TYPE s3, KEY_ID '{S3_KEY_ID}', SECRET '{secret}', REGION '{S3_REGION}', "
                    f"ENDPOINT '127.0.0.1:{s3_port}', URL_STYLE 'path', USE_SSL false)",
                    "SELECT sum(a) FROM read_csv('s3://bucket/x.csv')",
                ],
                **result,
            )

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
