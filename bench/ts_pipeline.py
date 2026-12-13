#!/usr/bin/env python3
"""The classification workflow (docs/WORKFLOW.md) run on synid-bench's headline cases:
what each step decides, how often it is right, how many LLM calls it costs — and where the
losses are, each attributed to the component that could remove it.

    ts_pipeline.py [--policy FILE] [--kinds K] [--also VERDICTS] [--synid RUN] [--jev RUN] [--in-sample]
        → out/PIPELINE.md, out/pipeline.json, out/pipeline_routes.jsonl

The files are split three ways by a hash of their identifier (ts_analyze.split): the grammars'
verdicts are measured on the development half; the validation quarter decides whether a change to
the pipeline is kept (bench/loop.py); the test quarter is what is reported, and is never used to
decide anything. --in-sample: verdicts from all the files (how the first versions were measured).

The policy (results/loop_policy.json when the loop has accepted changes, else the defaults below):
  1. candidates C = the languages the mapping gives for the file's extension.
  2. Synid's answer S is kept when it names a candidate, or when there is no candidate and its
     grammar does not refute it. A clash (S outside C), errors under S's grammar when the
     extension is ambiguous or unknown, and no answer all send the file on.
  3. tree-sitter narrows C (plus S): if exactly one language parses, it is the label. A parse
     counts when the tree has at least `kinds` distinct kinds of named nodes.
  4. otherwise the LLM is asked (here: Jev's stored answer among the languages of the file's
     extension, else over 2,140 languages — synid-bench's `jev-cascade-wide`, whose candidates
     for .m, .rpgle, .cbl and .fsf come from studies of those benchmarks)."""
import collections, json, sys
import paths
from ts_analyze import BENCH, OUT, SYNID, JEV, MANUAL, keys, pct, score, split

TREE = paths.WORK / "out-tree"
LLM = "entries/jev-cascade-wide.jsonl"  # Jev among the extension's candidates, else over 2,140 languages
DEFAULT = {
    "kinds": 5,                                        # a clean parse needs this many kinds of named nodes
    "usable": ["good", "candidates", "near", "weak"],  # verdicts of the grammars that are run
    "strict": ["good"],                                # … whose clean parse confirms a clash
    "verdicts": "dev",                                 # measured on the development half ("all": in-sample)
    "extensions": {},                                  # additions to the mapping: extension → languages
    "bases": False,                                    # drop an extension of a language that parses too (results/bases.json)
}
CASES = [("U1", "one language", "Synid names it"), ("U2", "one language", "Synid names another"),
         ("U3", "one language", "Synid gives none"), ("M1", "several languages", "Synid names one of them"),
         ("M2", "several languages", "Synid names one outside"), ("M3", "several languages", "Synid gives none, or several"),
         ("N1", "no candidate", "Synid names a language"), ("N2", "no candidate", "Synid gives none")]
CAUSES = [
    ("no candidate", "The extension is unknown or absent", "mapping: new extensions; context; heuristics"),
    ("mapping misses", "The true language is not among the extension's candidates", "mapping: add the language, or weights"),
    ("no grammar", "The true language has no usable grammar", "grammars: harvest, repair or synthesize"),
    ("own errors", "The true language's grammar leaves errors on the file", "grammars: dialects, preprocessor, relax"),
    ("several parse", "Several candidates parse", "queries that tell them apart; nested languages"),
    ("loose parse", "A wrong language parses (and the right one does not)", "content check; stricter grammar"),
    ("synid kept", "Synid's wrong answer was kept", "Synid; a refuting grammar"),
]
SPLITS = ("dev", "validation", "test")
_cache = {}


def policy_file():
    p = paths.RESULTS / "loop_policy.json"  # what the loop has accepted so far (bench/loop.py)
    return {**DEFAULT, **(json.loads(p.read_text()) if p.exists() else {})}


def data(synid=SYNID, jev=LLM):
    """everything the simulation reads, loaded once: cases, answers, clean parses (with their kinds)"""
    key = (synid, jev)
    if key in _cache:
        return _cache[key]
    D = {"cases": {}, "synid": {}, "jev": {}, "jev836": {}}
    for d in sorted((BENCH / "benchmarks").glob("bench-*")):
        tier = json.loads((d / "card.json").read_text()).get("headline_tier")
        D["synid"].update(score.read_run(d / synid)[1])
        D["jev"].update(score.read_run(d / jev.replace("{bench}", d.name))[1])
        D["jev836"].update(score.read_run(d / JEV)[1])
        for i, c in score.read_cases(d).items():
            if not tier or c.get("tier") == tier:
                c["bench"], c["split"] = d.name, split(i)
                D["cases"][i] = c
    D["stats"] = json.load(open(OUT / "grammar_stats.json"))
    D["clean"] = {}  # grammar → {case: kinds of named nodes}, for its clean parses
    for g in D["stats"]:
        p = TREE / (g + ".jsonl")
        if p.exists():
            D["clean"][g] = {r[0]: r[4] for r in map(json.loads, open(p))}
    local = OUT / "mapping.json"
    D["exts"] = json.load(open(local if local.exists() else paths.RESULTS / "mapping.json"))["extensions"]
    D["gkeys"] = {g: keys(D["stats"][g]["names"]) for g in D["stats"]}
    D["bases"] = json.load(open(paths.RESULTS / "bases.json"))["bases"]
    D["by_label"] = collections.defaultdict(set)  # name key → the cases labelled with that language
    for i, c in D["cases"].items():
        for k in keys(a for a in c["accept"].split(";") if a):
            D["by_label"][k].add(i)
    _cache[key] = D
    return D


def simulate(policy=None, synid=SYNID, jev=LLM, routes=None):
    """→ one record per headline case: its split, its case, which step settles it, whether the label is right,
    and, when it is not settled rightly without the LLM, the cause"""
    P = {**DEFAULT, **(policy or {})}
    D = data(synid, jev)
    vkey = "verdict_dev" if P["verdicts"] == "dev" else "verdict"
    verdict = {g: s[vkey] for g, s in D["stats"].items()}
    verdict.update(P.get("verdict_override", {}))
    usable = {g for g in D["clean"] if verdict[g] in P["usable"]}
    strict = {g for g in usable if verdict[g] in P["strict"]}
    by_key = collections.defaultdict(set)
    for g in usable:
        for k in D["gkeys"][g]:
            by_key[k].add(g)
    clean = D["clean"]
    if P.get("oracle"):  # what if these languages had a perfect grammar? (the loop's estimate of what is reachable)
        clean = dict(clean)
        for lang in P["oracle"]:
            g = "oracle:" + lang
            clean[g] = {i: 99 for k in keys([lang]) for i in D["by_label"].get(k, ())}
            usable.add(g); strict.add(g)
            for k in keys([lang]):
                by_key[k].add(g)
    exts = {**D["exts"], **{e: sorted(set(D["exts"].get(e, [])) | set(v)) for e, v in P["extensions"].items()}}
    K = P["kinds"]
    memo = {}

    def candidates(name):
        rest = name.lower()
        while "." in rest:
            rest = rest[rest.index("."):]
            if rest in exts:
                return exts[rest]
            rest = rest[1:]
        return []

    def grammars_of(lang):
        if lang not in memo:
            memo[lang] = {g for k in keys([lang]) for g in by_key.get(k, ())}
        return memo[lang]

    def parse(i, lang):
        """none (no usable grammar) | strict | clean | errors"""
        gs = grammars_of(lang)
        if not gs:
            return "none"
        ok = [g for g in gs if clean[g].get(i, -1) >= K]
        if any(g in strict for g in ok):
            return "strict"
        return "clean" if ok else "errors"

    records = []
    for i, c in D["cases"].items():
        a = D["synid"].get(i) or []
        C = candidates(c["filename"] or "")
        right = lambda lang: score.outcome(c, [lang]) == "right"
        named = len(a) == 1 and a[0] != "Text"
        S = a[0] if named else None
        in_c = named and any(keys([S]) & keys([x]) for x in C)
        grp = "N" if not C else "U" if len(C) == 1 else "M"
        case = grp + (("1" if (in_c or grp == "N") else "2") if named else ("2" if grp == "N" else "3"))
        jr = score.outcome(c, D["jev"].get(i)) == "right"
        ps = parse(i, S) if named else None
        keep = named and (in_c or not C) and not (ps == "errors" and grp != "U")
        if named and not in_c and C and ps == "strict":
            keep = True  # a clash, but a strict grammar confirms Synid
        pool = list(dict.fromkeys([*C, *(a if len(a) > 1 else [])]))
        left = [x for x in pool if parse(i, x) in ("strict", "clean")]
        if len(left) > 1:  # one grammar, several names: the grammar's own language stands for them
            def own(x):
                return any(score.name_key(x) in D["gkeys"][g] for g in grammars_of(x) if g in D["gkeys"])
            def shadowed(x):
                return not own(x) and any(y != x and own(y) and grammars_of(y) & grammars_of(x) for y in left)
            left = [x for x in left if not shadowed(x)] or left
        if len(left) > 1 and P["bases"]:  # an extension of a language that parses too is dropped
            def extends(x):
                b = D["bases"].get(x)
                while b:
                    if b in left:
                        return True
                    b = D["bases"].get(b)
                return False
            left = [x for x in left if not extends(x)] or left
        if keep:
            step, ok = "synid", right(S)
        elif len(left) == 1:
            step, ok = "tree-sitter", right(left[0])
        else:
            step, ok = "llm", jr
        r = {"id": i, "split": c["split"], "case": case, "step": step, "right": ok, "expected": c["expected"],
             "synid_right": bool(named and right(S)), "jev_right": jr,
             "jev836_right": score.outcome(c, D["jev836"].get(i)) == "right",
             "validated": bool(keep and ps in ("strict", "clean")),
             "fallback": bool(step == "llm" and named and right(S)), "cause": None,
             "label": (c["accept"].split(";")[0] or c["expected"]), "bench": c["bench"], "sha1_git": c["sha1_git"]}
        name = (c["filename"] or "").lower()
        r["ext"] = name[name.rindex("."):] if "." in name else ""
        if step == "llm" or not ok:
            truth = [x for x in pool if right(x)]
            r["cause"] = ("no candidate" if not C else "synid kept" if step == "synid" else "mapping misses" if not truth
                          else "no grammar" if all(parse(i, x) == "none" for x in truth)
                          else "several parse" if len(left) > 1 else "loose parse" if step == "tree-sitter"
                          else "own errors" if not any(parse(i, x) in ("strict", "clean") for x in truth) else "several parse")
        if routes is not None and step == "llm" and pool:
            opts = pool + ([S] if named and not in_c else [])
            routes.append({"bench": c["bench"], "case_id": i, "sha1_git": c["sha1_git"], "filename": c["filename"], "case": case,
                           "options": opts, "parse": {x: parse(i, x) for x in opts},
                           "eliminated": [x for x in opts if parse(i, x) == "errors"
                                          and any(verdict[g] in ("good", "candidates") for g in grammars_of(x))],
                           "truth": [x for x in opts if right(x)]})
        records.append(r)
    return records


def aggregate(records, which=None):
    """→ totals, per case, losses by cause, cost curve, for the records of one split (None: all)"""
    rs = [r for r in records if which is None or r["split"] == which]
    n = len(rs)
    tot, T, L = collections.Counter(n=n), {c[0]: collections.Counter() for c in CASES}, collections.defaultdict(collections.Counter)
    for r in rs:
        t, s = T[r["case"]], r["step"]
        for x in (tot, t):
            x[s] += 1; x[s + ":right"] += r["right"]; x["right"] += r["right"]
        t["n"] += 1; t["synid_right"] += r["synid_right"]; t["llm:fallback"] += r["fallback"]
        t["validated"] += r["validated"]; t["validated:right"] += r["validated"] and r["synid_right"]
        tot["synid_alone"] += r["synid_right"]; tot["jev_alone"] += r["jev_right"]; tot["jev836_alone"] += r["jev836_right"]
        if r["cause"]:
            x = L[r["cause"]]
            x["n"] += 1; x["llm"] += s == "llm"; x["llm_right"] += s == "llm" and r["right"]; x["wrong"] += not r["right"]
            x[r["case"]] += 1
    base = tot["synid:right"] + tot["tree-sitter:right"] + sum(t["llm:fallback"] for t in T.values())
    steps = sorted(((T[k]["llm:right"] - T[k]["llm:fallback"], T[k]["llm"], k) for k, _, _ in CASES if T[k]["llm"]),
                   key=lambda x: -x[0] / x[1])
    curve, acc, calls = [{"case": None, "calls": 0, "right": base}], base, 0
    for gain, kc, k in steps:
        acc += gain; calls += kc
        curve.append({"case": k, "calls": calls, "right": acc, "gain_per_100": round(100 * gain / kc)})
    return {"n": n, "total": tot, "cases": T, "losses": L, "curve": curve}


def indicators(records, which):
    a = aggregate(records, which)
    t, n = a["total"], max(1, a["n"])
    return {"n": a["n"], "right": t["right"] / n, "llm": t["llm"] / n, "no_llm": a["curve"][0]["right"] / n,
            "tree_sitter": t["tree-sitter"] / n, "tree_sitter_right": t["tree-sitter:right"] / max(1, t["tree-sitter"])}


def main():
    arg = lambda name, default=None: sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default
    P = json.loads(open(arg("--policy")).read()) if "--policy" in sys.argv else policy_file()
    if "--kinds" in sys.argv:
        P["kinds"] = int(arg("--kinds"))
    if "--also" in sys.argv:
        P["usable"] = P["usable"] + arg("--also").split(",")
    if "--in-sample" in sys.argv:
        P["verdicts"] = "all"
    variant = any(x in sys.argv for x in ("--policy", "--kinds", "--also", "--synid", "--jev", "--in-sample"))
    routes = []
    recs = simulate(P, arg("--synid", SYNID), arg("--jev", LLM), routes)
    if variant:
        for s in SPLITS:
            x = indicators(recs, s)
            print(f"{s:10} right {100 * x['right']:.1f} %  LLM for {100 * x['llm']:.1f} %  no LLM {100 * x['no_llm']:.1f} %  "
                  f"tree-sitter settles {100 * x['tree_sitter']:.1f} % → {100 * x['tree_sitter_right']:.1f} %")
        return
    with open(OUT / "pipeline_routes.jsonl", "w") as f:
        for r in routes:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    A = aggregate(recs, "test")
    n, tot, T, loss = A["n"], A["total"], A["cases"], A["losses"]
    insample = simulate({**P, "verdicts": "all"}, arg("--synid", SYNID), arg("--jev", LLM))

    R = []
    w = R.append
    w("# The workflow on synid-bench: what each step decides, and where the losses are\n")
    w(f"*Reported on the test quarter of the headline cases ({n:,} files), which decided nothing: the grammars' verdicts "
      f"come from the development half, and changes to the pipeline are accepted on the validation quarter. Synid 48c3c45; "
      f"LLM step: Jev's stored answers among the languages of the file's extension, else over 2,140 languages (synid-bench's "
      f"`jev-cascade-wide`); grammars run: verdicts {', '.join(P['usable'])}; a clean parse needs at least {P['kinds']} kinds "
      f"of named nodes. Generated by `bench/ts_pipeline.py`. The benchmark's mix is not the archive's.*\n")
    w("## The whole pipeline\n")
    w("| | files | right |\n|---|---:|---:|")
    w(f"| Synid alone | {n:,} | {pct(tot['synid_alone'], n)} |")
    w(f"| Jev alone, over Linguist's 836 languages (an LLM for every file) | {n:,} | {pct(tot['jev836_alone'], n)} |")
    w(f"| Jev alone, among the extension's candidates, else 2,140 languages (an LLM for every file) | {n:,} | {pct(tot['jev_alone'], n)} |")
    w(f"| **The workflow** | {n:,} | **{pct(tot['right'], n)}** |")
    for s, lbl in (("synid", "settled by Synid's answer"), ("tree-sitter", "settled by tree-sitter"), ("llm", "sent to the LLM")):
        w(f"| … {lbl} | {tot[s]:,} ({pct(tot[s], n)}) | {pct(tot[s + ':right'], tot[s])} |")
    w("\n## The three parts of the benchmark\n")
    w("| files | n | workflow right | sent to the LLM | right with no LLM | settled by tree-sitter, and right |\n|---|---:|---:|---:|---:|---:|")
    for name, rs, s in [("development half (verdicts and proposals)", recs, "dev"), ("validation quarter (decides)", recs, "validation"),
                        ("**test quarter (reported)**", recs, "test"), ("all, with verdicts measured on all (in-sample)", insample, None)]:
        x = indicators(rs, s)
        w(f"| {name} | {x['n']:,} | {100 * x['right']:.1f} % | {100 * x['llm']:.1f} % | {100 * x['no_llm']:.1f} % | "
          f"{100 * x['tree_sitter']:.1f} %, {100 * x['tree_sitter_right']:.1f} % |")
    usd = lambda calls: f"{calls / n * 1e6 * 0.0002:,.0f}"
    names = {k: f"{g}, {s}" for k, g, s in CASES}
    w("\n## Cost against accuracy\n")
    w("The LLM is the only step paid per file. Below it is added one case at a time, where it gains most per call first. "
      "Without the LLM, a file that would go to it keeps Synid's answer if there is one. Dollars: for a million files, at "
      "$0.0002 a call, with one call a file when the LLM chooses among an extension's candidates and five when it has to "
      "search a long list.\n")
    w("| LLM asked for | files sent to the LLM | right | gain per 100 calls | $ per million files (1 call) | (5 calls) |\n|---|---:|---:|---:|---:|---:|")
    w(f"| nothing: Synid, the mapping and tree-sitter only | 0 % | {pct(A['curve'][0]['right'], n)} | | 0 | 0 |")
    for c in A["curve"][1:]:
        w(f"| + {names[c['case']]} | {pct(c['calls'], n)} | {pct(c['right'], n)} | {c['gain_per_100']:+d} | {usd(c['calls'])} | {usd(5 * c['calls'])} |")
    w(f"| every file (Jev alone, among candidates) | 100 % | {pct(tot['jev_alone'], n)} | | {usd(n)} | {usd(5 * n)} |")
    w("\n## By case\n")
    w("| the extension proposes | Synid | files | Synid right | kept: Synid's answer | of which validated by a parse | settled by tree-sitter | sent to the LLM | workflow right |\n|---|---|---:|---:|---:|---:|---:|---:|---:|")
    cell = lambda t, s: f"{t[s]:,} → {pct(t[s + ':right'], t[s])}" if t[s] else "—"
    for k, g, s in CASES:
        t = T[k]
        w(f"| {g} | {s} | {t['n']:,} ({pct(t['n'], n)}) | {pct(t['synid_right'], t['n']) if k[1] != '3' and k != 'N2' else '—'} | "
          f"{cell(t, 'synid')} | {cell(t, 'validated')} | {cell(t, 'tree-sitter')} | {cell(t, 'llm')} | {pct(t['right'], t['n'])} |")
    w("\nEach cell: files → share of them labelled rightly.\n")
    w("## Where the losses are\n")
    w("Every file that the workflow does not settle rightly without an LLM, attributed to the first cause that applies. "
      "This is the list of what to improve: the first number is the stake, the last column who can act.\n")
    w("| cause | files | of the benchmark | the LLM rescues | still wrong | mostly in | lever |\n|---|---:|---:|---:|---:|---|---|")
    for key, label, lever in sorted(CAUSES, key=lambda c: -loss[c[0]]["n"]):
        x = loss[key]
        if x["n"]:
            top = ", ".join(f"{k} ({x[k]})" for k, _, _ in sorted(CASES, key=lambda c: -x[c[0]])[:2] if x[k])
            w(f"| {label} | {x['n']:,} | {pct(x['n'], n)} | {x['llm_right']:,} | {x['wrong']:,} | {top} | {lever} |")
    allL = sum(x["n"] for x in loss.values())
    w(f"| **total** | **{allL:,}** | {pct(allL, n)} | {sum(x['llm_right'] for x in loss.values()):,} | {sum(x['wrong'] for x in loss.values()):,} | | |")
    json.dump({"policy": P, "split": "test", **A, "splits": {s: indicators(recs, s) for s in SPLITS},
               "in_sample": indicators(insample, None),
               "causes": [{"key": k, "label": l, "lever": v} for k, l, v in CAUSES]}, open(OUT / "pipeline.json", "w"), indent=1)
    (OUT / "PIPELINE.md").write_text("\n".join(R) + "\n")
    print("\n".join(R))


if __name__ == "__main__":
    main()
