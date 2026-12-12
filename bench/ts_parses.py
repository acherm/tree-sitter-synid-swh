#!/usr/bin/env python3
"""The parses of ts_matrix.py in a compact form, to replay the analyses without the benchmark
files and without parsing anything.

    ts_parses.py pack      out/<bench>/<grammar>.jsonl  →  results/parses/<bench>.json.xz
    ts_parses.py unpack    results/parses/*.json.xz     →  out/<bench>/<grammar>.jsonl, out/sizes.json

Kept exactly: the status of every (file, grammar) pair, and for a tree with errors whose ERROR
nodes cover at most 20 % of the file, the numbers of ERROR and MISSING nodes and the bytes in
error. Not kept: those numbers for the other trees with errors (unpacked as one ERROR node over the
whole file — every analysis here puts them in the same "> 20 %" class), node counts, and the time
of each parse (the total per grammar is kept and spread evenly). For each clean parse, the number
of distinct kinds of named nodes and the share of the file under its largest leaf are kept too
(what ts_content.py and the content check of ts_pipeline.py read). Grammars whose runs are incomplete
(not present for every benchmark) are left out."""
import collections, glob, json, lzma, os, sys
import ts_matrix as tm

import paths

DST = str(paths.RESULTS / "parses")
TREE = str(paths.WORK / "out-tree")
CODE = {"ok": "o", "err": "e", "timeout": "t", "hang": "h", "crash": "c", "skipped": "s", "empty": "z"}
NAME = {v: k for k, v in CODE.items()}


def sizes(bench):
    out = []
    for _, sha in tm.cases(bench):
        f = os.path.join(tm.BENCH_ROOT, bench, "files", sha)
        out.append(os.path.getsize(f) if os.path.exists(f) else 0)
    return out


def tree_stats():
    """out-tree/<grammar>.jsonl (ts_tree.py) → {grammar: {case: (kinds, largest leaf as % of the file)}}"""
    out = {}
    for p in glob.glob(os.path.join(TREE, "*.jsonl")):
        d = out[os.path.basename(p)[:-6]] = {}
        for line in open(p):
            r = json.loads(line)
            d[r[0]] = (r[4], round(100 * r[5] / max(1, r[1])))
    return out


def pack():
    benches = sorted(b for b in os.listdir(tm.OUT) if b.startswith("bench-"))
    present = collections.Counter(os.path.basename(p)[:-6] for p in glob.glob(os.path.join(tm.OUT, "bench-*", "*.jsonl")))
    grammars = sorted(g for g, n in present.items() if n == len(benches))
    os.makedirs(DST, exist_ok=True)
    trees = tree_stats()
    for b in benches:
        ids, sz = [c for c, _ in tm.cases(b)], sizes(b)
        pos = {c: k for k, c in enumerate(ids)}
        gs = {}
        for g in grammars:
            status, near, ms = ["?"] * len(ids), {}, 0.0
            for line in open(os.path.join(tm.OUT, b, g + ".jsonl")):
                i, st, ne, nm, eb, nn, t = json.loads(line)
                k = pos[i]
                status[k] = CODE[st]
                ms += t
                if st == "err" and eb <= 0.2 * max(1, sz[k]):
                    near[k] = [ne, nm, eb]
            gs[g] = {"status": "".join(status), "near": near, "ms": round(ms, 1)}
            t = trees.get(g)
            if t:  # for each clean parse, in order: kinds of named nodes, largest leaf (% of the file)
                ok = [t.get(ids[k], (0, 0)) for k, c in enumerate(status) if c == "o"]
                gs[g]["kinds"], gs[g]["leaf"] = [x[0] for x in ok], [x[1] for x in ok]
        raw = json.dumps({"bench": b, "cases": ids, "bytes": sz, "grammars": gs}, separators=(",", ":")).encode()
        with lzma.open(os.path.join(DST, b + ".json.xz"), "wb", preset=9) as f:
            f.write(raw)
        print(b, len(ids), "cases,", len(gs), "grammars,", os.path.getsize(os.path.join(DST, b + ".json.xz")) // 1024, "kB")


def unpack():
    all_sizes = {}
    os.makedirs(TREE, exist_ok=True)
    for p in glob.glob(os.path.join(TREE, "*.jsonl")):
        os.remove(p)
    for p in sorted(glob.glob(os.path.join(DST, "*.json.xz"))):
        d = json.loads(lzma.open(p).read())
        b, ids, sz = d["bench"], d["cases"], d["bytes"]
        all_sizes.update(zip(ids, sz))
        os.makedirs(os.path.join(tm.OUT, b), exist_ok=True)
        for g, x in d["grammars"].items():
            parsed = sum(1 for c in x["status"] if c in "oe") or 1
            with open(os.path.join(tm.OUT, b, g + ".jsonl"), "w") as f:
                for k, c in enumerate(x["status"]):
                    ne, nm, eb = x["near"].get(str(k), [1, 0, sz[k]]) if c == "e" else [0, 0, 0]
                    f.write(json.dumps([ids[k], NAME[c], ne, nm, eb, 0, round(x["ms"] / parsed, 3) if c in "oe" else 0]) + "\n")
            if "kinds" in x:  # the tree records, as ts_tree.py writes them (node counts and depth are not kept)
                ok = [k for k, c in enumerate(x["status"]) if c == "o"]
                with open(os.path.join(TREE, g + ".jsonl"), "a") as f:
                    for k, kd, lf in zip(ok, x["kinds"], x["leaf"]):
                        f.write(json.dumps([ids[k], sz[k], 0, 0, kd, round(lf * sz[k] / 100), 0, {}]) + "\n")
        print(b, len(d["grammars"]), "grammars")
    json.dump(all_sizes, open(os.path.join(tm.OUT, "sizes.json"), "w"))


if __name__ == "__main__":
    {"pack": pack, "unpack": unpack}[sys.argv[1]]()
