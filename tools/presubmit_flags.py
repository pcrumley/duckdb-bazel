#!/usr/bin/env python3
"""Print the Bazel flags a module version's presubmit.yml gives its tasks on this platform.

    bazel build $(tools/presubmit_flags.py duckdb 2.0.1) @duckdb//:duckdb

The Bazel Central Registry's presubmit passes these flags, so a rehearsal has to as well.
Reads the quoted "--flag" list items without a YAML parser, which the runners do not all
have. A flag that sets the C++ standard is printed only in the spelling this platform's
compiler takes: /std: on Windows, -std= elsewhere.
"""

import pathlib
import platform
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main() -> int:
    if len(sys.argv) != 3:
        sys.exit(__doc__.splitlines()[2].strip())
    presubmit = ROOT / "modules" / sys.argv[1] / sys.argv[2] / "presubmit.yml"
    windows = platform.system() == "Windows"
    flags = []
    for flag in re.findall(r'^\s*-\s*"(--[^"]+)"\s*$', presubmit.read_text(), re.MULTILINE):
        if ("=/std:" in flag and not windows) or ("=-std=" in flag and windows):
            continue
        if flag not in flags:
            flags.append(flag)
    print(" ".join(flags))
    return 0


if __name__ == "__main__":
    sys.exit(main())
