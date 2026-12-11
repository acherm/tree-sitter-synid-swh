#!/usr/bin/env python3
"""Lever 2: what is in a clean tree. For every (file, grammar) pair that parsed cleanly
(out/, from ts_matrix.py), parse again and describe the tree → out-tree/<grammar>.jsonl:
    [case_id, bytes, nodes, named, kinds, max_leaf_bytes, depth, {kind: count} (8 most frequent)]
nodes: nodes visited (capped at CAP); named: named nodes; kinds: distinct kinds of named nodes;
max_leaf_bytes: the largest span a single leaf covers (a grammar that swallows the file in one
`text` or `content` node has max_leaf_bytes ≈ bytes and a handful of nodes)."""
import collections, glob, json, os, signal, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import ts_matrix as tm

DST = os.path.join(tm.HERE, "out-tree")
CAP = 30000


def child(grammar):
    import tree_sitter as ts
    parser = ts.Parser(tm.load(grammar))
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    tmp = os.path.join(DST, grammar + ".part")
    with open(tmp, "w") as out:
        for b in sorted(os.listdir(tm.OUT)):
            src_rows = os.path.join(tm.OUT, b, grammar + ".jsonl")
            if not b.startswith("bench-") or not os.path.exists(src_rows):
                continue
            clean = {json.loads(l)[0] for l in open(src_rows) if '"ok"' in l}
            for case_id, sha in tm.cases(b):
                if case_id not in clean:
                    continue
                src = open(os.path.join(tm.BENCH_ROOT, b, "files", sha), "rb").read()
                signal.alarm(20)
                tree = parser.parse(src)
                cur = tree.walk()
                n = named = depth = maxdepth = maxleaf = 0
                kinds = collections.Counter()
                done = False
                while not done and n < CAP:
                    node = cur.node
                    n += 1
                    if node.is_named:
                        named += 1
                        kinds[node.type] += 1
                    if cur.goto_first_child():
                        depth += 1
                        maxdepth = max(maxdepth, depth)
                        continue
                    maxleaf = max(maxleaf, node.end_byte - node.start_byte)
                    while not cur.goto_next_sibling():
                        if not cur.goto_parent():
                            done = True
                            break
                        depth -= 1
                signal.alarm(0)
                out.write(json.dumps([case_id, len(src), n, named, len(kinds), maxleaf, maxdepth,
                                      dict(kinds.most_common(8))]) + "\n")
    os.replace(tmp, os.path.join(DST, grammar + ".jsonl"))


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--child":
        return child(sys.argv[2])
    os.makedirs(DST, exist_ok=True)
    grammars = sorted({os.path.basename(p)[:-6] for p in glob.glob(os.path.join(tm.OUT, "bench-*", "*.jsonl"))})
    todo = [g for g in grammars if not os.path.exists(os.path.join(DST, g + ".jsonl"))]
    print(len(todo), "grammars", flush=True)

    def run(g):
        p = subprocess.run([sys.executable, os.path.abspath(__file__), "--child", g], capture_output=True, text=True)
        return g, p.returncode, (p.stderr.strip().splitlines() or [""])[-1][:200]

    with ThreadPoolExecutor(max(1, (os.cpu_count() or 4) - 2)) as ex:
        for k, (g, rc, err) in enumerate(ex.map(run, todo), 1):
            if rc:
                print("FAILED", g, rc, err, flush=True)
            if k % 50 == 0:
                print(k, flush=True)
    print("done")


if __name__ == "__main__":
    main()
