#!/usr/bin/env python3
"""Delete the disk caches of a branch that a newer one has superseded.

    tools/prune_caches.py <owner/repository> <ref> [--dry-run]

Every CI run saves its disk caches under new keys, and a restore takes the newest, so the
older ones of the same job and branch are never read again. This keeps the newest cache of
each job on <ref>, refs/pull/35/merge say, and deletes the rest.

A cache key is the job's name, a hash of the build files and, after a failed job, a suffix:

    disk-cache-unittest-Linux-X64-<64 hex digits>[-failed-<run id>-<attempt>]

Uses the gh command, which needs a token that may write to Actions.
"""

import argparse
import json
import re
import subprocess
import sys

PREFIX = "disk-cache-"
HASH_AND_SUFFIX = re.compile(r"-[0-9a-f]{64}(-failed-\d+-\d+)?$")


def gh_api(*arguments: str) -> str:
    return subprocess.run(["gh", "api", *arguments], check=True, stdout=subprocess.PIPE, text=True).stdout


def caches_newest_first(repository: str, ref: str) -> list[dict]:
    """The disk caches of `ref`, each with its "id", "key" and "created_at"."""
    output = gh_api(
        "--paginate",
        "--jq",
        ".actions_caches[]",
        f"repos/{repository}/actions/caches?ref={ref}&key={PREFIX}&sort=created_at&direction=desc&per_page=100",
    )
    caches = [json.loads(line) for line in output.splitlines()]
    # "created_at" is a UTC time in ISO format, so it sorts as a string.
    return sorted(caches, key=lambda cache: cache["created_at"], reverse=True)


def job_of(key: str) -> str | None:
    """The key without its hash and suffix, or None for a key of another form."""
    job, matches = HASH_AND_SUFFIX.subn("", key)
    return job if matches else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repository", help="owner/name")
    parser.add_argument("ref", help="the branch's ref, such as refs/heads/main")
    parser.add_argument("--dry-run", action="store_true", help="only print what would be deleted")
    args = parser.parse_args()

    jobs_seen = set()
    unknown = 0
    for cache in caches_newest_first(args.repository, args.ref):
        job = job_of(cache["key"])
        if job is None:
            # GitHub records nothing about the job that saved a cache, only the key. One
            # that is not understood is left alone, and fails the run: the workflow's
            # keys and HASH_AND_SUFFIX above no longer agree.
            print(f"::error::not a key this script knows, kept: {cache['key']}")
            unknown += 1
            continue
        if job not in jobs_seen:
            jobs_seen.add(job)
            print(f"keeping  {cache['key']}")
            continue
        print(f"deleting {cache['key']}")
        if not args.dry_run:
            gh_api("--method", "DELETE", f"repos/{args.repository}/actions/caches/{cache['id']}")
    return 1 if unknown else 0


if __name__ == "__main__":
    sys.exit(main())
