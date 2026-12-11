#!/usr/bin/env python3
"""Build a tree-sitter grammar that is not in the pack into extra/<name>.dylib.

    ts_extra.py <name> <grammar directory> [--generate]

<name> is the grammar's C name (the `tree_sitter_<name>` symbol); `name@variant` keeps several
builds of one language side by side. --generate runs `tree-sitter generate` first (needed when
src/parser.c is not committed, or for a grammar.js written here)."""
import os, subprocess, sys

import paths

HERE = str(paths.WORK)


def main():
    name, src = sys.argv[1], os.path.abspath(sys.argv[2])
    if "--generate" in sys.argv or not os.path.exists(os.path.join(src, "src", "parser.c")):
        subprocess.run(["tree-sitter", "generate"], cwd=src, check=True)
    os.makedirs(os.path.join(HERE, "extra"), exist_ok=True)
    out = os.path.join(HERE, "extra", name + ".dylib")
    subprocess.run(["tree-sitter", "build", "-o", out, src], check=True)
    import ts_matrix
    lang = ts_matrix.load(name)
    print(f"{out}: ABI {lang.abi_version}, {lang.node_kind_count} node kinds")


if __name__ == "__main__":
    main()
