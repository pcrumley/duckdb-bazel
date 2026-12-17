"""Chooses flags on Windows by the compiler: MSVC-style or GNU-style."""

# The names toolchains give, in cc_toolchain's `compiler`, to the compilers that take
# GNU-style flags on Windows: Bazel's own MinGW toolchain is mingw-gcc, and others use gcc
# or clang. Clang's MSVC-style driver is clang-cl.
WINDOWS_GNU_COMPILERS = [
    "mingw-gcc",
    "gcc",
    "clang",
]

def windows_select(msvc, gnu, other):
    """A select() between MSVC-style and GNU-style compilers on Windows, and the rest.

    Args:
      msvc: the value on Windows, unless the compiler is one of WINDOWS_GNU_COMPILERS.
      gnu: the value on Windows with one of those, such as MinGW.
      other: the value on every other operating system.
    """
    return select({
        Label("//:windows_gnu_" + compiler): gnu
        for compiler in WINDOWS_GNU_COMPILERS
    } | {
        Label("//:windows"): msvc,
        "//conditions:default": other,
    })
