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
    # GitHub is asked for the newest first, and for every page (--paginate), so a branch
    # with more than a hundred caches is listed whole. Sorted here all the same, not to
    # depend on that order. "created_at" is a UTC time such as
    # 2026-12-01T22:24:31.123456Z, so the later time is the greater string.
    return sorted(caches, key=lambda cache: cache["created_at"], reverse=True)


def job_of(key: str) -> str:
    return HASH_AND_SUFFIX.sub("", key)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repository", help="owner/name")
    parser.add_argument("ref", help="the branch's ref, such as refs/heads/main")
    parser.add_argument("--dry-run", action="store_true", help="only print what would be deleted")
    args = parser.parse_args()

    jobs_seen = set()
    for cache in caches_newest_first(args.repository, args.ref):
        job = job_of(cache["key"])
        if job not in jobs_seen:
            jobs_seen.add(job)
            print(f"keeping  {cache['key']}")
            continue
        print(f"deleting {cache['key']}")
        if not args.dry_run:
            gh_api("--method", "DELETE", f"repos/{args.repository}/actions/caches/{cache['id']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
