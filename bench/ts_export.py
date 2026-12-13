#!/usr/bin/env python3
"""Hand the work over to ts_classifier: a registry of native grammars and a mapping file.

    ts_export.py            → registry/native/<grammar>/<tag>.dylib  and  out/mapping.json

Registry: every grammar measured here — the pack's (tag `pack-2.1.0`) and those built in extra/
(tag: their variant: `ibmi`, `forest`, `synth`…) — under the name of its `tree_sitter_<name>`
symbol, which is what ts_classifier's native source loads. Files are copied (the registry does
not follow links).

Mapping (the input of `ts_indexer check`): extension → candidate languages (PL-ultimate-llm's
mapping, tools/data/pl_candidates.json of synid-bench); language → grammars, best first, each
with its verdict measured on synid-bench (out/grammar_stats.json, from ts_coverage.py), and for
a few permissive grammars the construct a file must contain (`require`)."""
import csv, glob, json, os, re, shutil, subprocess, sys
from ts_analyze import BENCH, OUT, keys, score
from ts_coverage import REUSE

import paths

HERE = str(paths.WORK)
REG = os.path.join(HERE, "registry", "native")
PACK = str(paths.PACK_CACHE)
MIN_KINDS = 5  # a clean parse counts with at least this many kinds of named nodes (ts_content.py)
REQUIRE = {"php": "(php_tag)"}  # grammar → a query that must match for a clean parse to count
# the pack's grammars whose library is not named after them
PACK_LIB = {"avro": "apache_avro", "csharp": "c_sharp", "css": "css_orchard", "embeddedtemplate": "embedded_template",
            "java": "java_orchard", "javascript": "javascript_orchard", "nushell": "nu", "python": "python_orchard",
            "rust": "rust_orchard", "tsql": "TSQL", "vb": "vb_dotnet"}
RANK = ["good", "candidates", "near", "permissive", "weak", "unmeasured", "broken"]


def symbol(lib):
    out = subprocess.run(["nm", "-gU", lib], capture_output=True, text=True).stdout
    syms = re.findall(r" _tree_sitter_(\w+)$", out, re.M)
    syms = [s for s in syms if "external_scanner" not in s]
    return min(syms, key=len) if syms else None


def main():
    BASES = json.load(open(paths.RESULTS / "bases.json"))
    out_name = "mapping-proposed.json" if "--with-proposed" in sys.argv else "mapping.json"
    stats = json.load(open(OUT / "grammar_stats.json"))
    ref = {}  # our grammar name → ts_classifier's --lang
    rejected = {g for g, v in json.load(open(paths.RESULTS / "loop_policy.json")).get("verdict_override", {}).items() if v == "rejected"} \
        if (paths.RESULTS / "loop_policy.json").exists() else set()
    for g in stats:
        if g in rejected:  # a grammar the loop tried and did not keep
            continue
        if "@" in g or g == "golo":
            lib, tag = os.path.join(HERE, "extra", g + ".dylib"), (g.split("@")[1] if "@" in g else "synth")
        else:
            lib, tag = os.path.join(PACK, f"libtree_sitter_{PACK_LIB.get(g, g)}.dylib"), "pack-2.1.0"
        if not os.path.exists(lib):
            continue
        sym = symbol(lib)
        if not sym:
            continue
        d = os.path.join(REG, sym.lower())  # the loader also tries the upper-case symbol
        os.makedirs(d, exist_ok=True)
        dst = os.path.join(d, tag + ".dylib")
        if not os.path.exists(dst):
            shutil.copy(lib, dst)
        ref[g] = f"native:{sym.lower()}@{tag}"

    absent = sorted(g for g in stats if g not in ref)
    if absent:
        print("NOT in the registry (library or symbol not found):", ", ".join(absent))
    cand = json.load(open(BENCH / "tools" / "data" / "pl_candidates.json"))
    name = lambda pid: cand["languages"][pid].get("linguist") or cand["languages"][pid]["name"]
    languages = {}
    for pid, l in cand["languages"].items():
        lk = keys([n for n in [l.get("linguist"), l.get("name"), *l.get("aliases", [])] if n])
        gs = [g for g in ref if keys(stats[g]["names"]) & lk]
        gs += [g for g, others in REUSE.items() if g in ref and g not in gs and keys(others) & lk]  # parsed by another's grammar
        own_name = keys([l.get("linguist") or l["name"]])  # a grammar named after the language comes first
        gs.sort(key=lambda g: (not (keys(stats[g]["names"][:1]) & own_name) or stats[g]["verdict"] in ("broken", "permissive"),
                               RANK.index(stats[g]["verdict"]),
                               -(stats[g].get("own_ok", 0) / max(1, stats[g].get("own", 0))), stats[g]["far"]))
        if gs:
            languages[name(pid)] = {"grammars": [
                {"lang": ref[g], "verdict": stats[g]["verdict"],
                 # the grammar is this language's own (not borrowed through an alias, or from the format it is built on)
                 "own": bool(keys(stats[g]["names"]) & {score.name_key(name(pid))}),
                 **({"require": REQUIRE[g]} if g in REQUIRE else {}),
                 "measured": {"own_files": stats[g].get("own", 0), "clean": stats[g].get("own_ok", 0),
                              "within_1pct": stats[g].get("own_near", 0), "false_accept_rate": round(stats[g]["far"], 4)}}
                for g in gs]}
    extensions = {e: sorted({name(p) for p in pids}) for e, pids in cand["by_ext"].items()}
    filenames = {f: sorted({name(p) for p in pids}) for f, pids in cand["by_filename"].items()}
    out = {"version": 2, "min_kinds": MIN_KINDS,
           "source": "synid-bench parses (ts_matrix.py, ts_coverage.py); candidates: " + cand["source"],
           "verdicts": {"good": "parses at least 70 % of its language's files and at most 2 % of the others",
                        "candidates": "parses its language, and more than 2 % of the other files",
                        "near": "at least 70 % of its language's files within 1 % of bytes in error",
                        "weak": "fails most of its language's files", "permissive": "parses at least half of all files",
                        "broken": "hangs or crashes", "unmeasured": "fewer than 3 files of its language"},
           "extensions": extensions, "filenames": filenames, "languages": languages,
           "bases": {**BASES["bases"], **(BASES.get("proposed", {}) if "--with-proposed" in sys.argv else {})},
           "refinements": {k: {"query": v["query"], "capture": v["capture"], "labels": v["labels"]}
                           for k, v in json.load(open(paths.RESULTS / "refinements.json")).items() if k != "about"}}
    json.dump(out, open(OUT / out_name, "w"), indent=1, ensure_ascii=False)
    import collections
    print(len(ref), "grammars in the registry;", len(languages), "languages with a grammar;", len(extensions), "extensions")
    print(collections.Counter(l["grammars"][0]["verdict"] for l in languages.values()))


if __name__ == "__main__":
    main()
