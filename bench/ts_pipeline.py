#!/usr/bin/env python3
"""The classification workflow (docs/WORKFLOW.md) run on synid-bench's headline cases:
what each step decides, how often it is right, how many LLM calls it costs — and where the
losses are, each attributed to the component that could remove it.

    ts_pipeline.py [--kinds K]     → out/PIPELINE.md, out/pipeline.json

--kinds K: a clean parse counts only if its tree has at least K distinct kinds of named nodes
(the content check of ts_content.py; default 5, 0 to turn it off).

The policy:
  1. candidates C = the languages the mapping gives for the file's extension.
  2. Synid's answer S is kept when it names a candidate, or when there is no candidate and its
     grammar does not refute it. A clash (S outside C), errors under S's grammar when the
     extension is ambiguous or unknown, and no answer all send the file on.
  3. tree-sitter narrows C (plus S): if exactly one language parses, it is the label.
  4. otherwise the LLM is asked (here: Jev's stored answer among the languages of the file's
     extension, else over 2,140 languages — synid-bench's `jev-cascade-wide`, whose candidates
     for .m, .rpgle, .cbl and .fsf come from studies of those benchmarks).
In-sample: the grammars' verdicts were measured on these files."""
import collections, json, sys
import paths
from ts_analyze import BENCH, OUT, SYNID, JEV, MANUAL, complete_grammars, keys, pct, score

TREE = paths.WORK / "out-tree"
LLM = "entries/jev-cascade-wide.jsonl"  # Jev among the extension's candidates, else over 2,140 languages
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


def main():
    K = int(sys.argv[sys.argv.index("--kinds") + 1]) if "--kinds" in sys.argv else 5
    benches = sorted(p.name for p in OUT.glob("bench-*"))
    stats = json.load(open(OUT / "grammar_stats.json"))
    grammars = [g for g in complete_grammars(benches) if g in stats]
    gkeys = {g: keys(MANUAL.get(g, [g.split("@")[0]])) for g in grammars}
    local = OUT / "mapping.json"
    exts = json.load(open(local if local.exists() else paths.RESULTS / "mapping.json"))["extensions"]
    also = tuple(sys.argv[sys.argv.index("--also") + 1].split(",")) if "--also" in sys.argv else ()  # try more verdicts
    usable = {g for g in grammars if stats[g]["verdict"] in ("good", "candidates", "near", "weak") + also}
    strict = {g for g in grammars if stats[g]["verdict"] == "good"}
    reliable = {g for g in grammars if stats[g]["verdict"] in ("good", "candidates")}  # errors under these eliminate
    by_key = collections.defaultdict(list)
    for g in usable:
        for k in gkeys[g]:
            by_key[k].append(g)

    M = collections.defaultdict(dict)
    for b in benches:
        for g in usable:
            for line in open(OUT / b / (g + ".jsonl")):
                r = json.loads(line)
                M[r[0]][g] = r[1]
    kinds = collections.defaultdict(dict)
    if K:
        for g in usable:
            p = TREE / (g + ".jsonl")
            if p.exists():
                for line in open(p):
                    r = json.loads(line)
                    kinds[r[0]][g] = r[4]

    def candidates(name):
        rest = name.lower()
        while "." in rest:
            rest = rest[rest.index("."):]
            if rest in exts:
                return exts[rest]
            rest = rest[1:]
        return []

    def parse(i, lang):
        """none (no usable grammar) | strict | clean | errors"""
        gs = {g for k in keys([lang]) for g in by_key.get(k, ())}
        if not gs:
            return "none"
        ok = [g for g in gs if M[i].get(g) == "ok" and (not K or kinds[i].get(g, K) >= K)]
        if any(g in strict for g in ok):
            return "strict"
        return "clean" if ok else "errors"

    def eliminated(i, lang):
        """the language has a grammar that parses at least 70 % of its files, and the file does not parse"""
        gs = {g for k in keys([lang]) for g in by_key.get(k, ())}
        return bool(gs & reliable) and parse(i, lang) == "errors"

    routes = open(OUT / "pipeline_routes.jsonl", "w")  # the files sent to the LLM that have candidates
    T = {c[0]: collections.Counter() for c in CASES}
    loss = collections.defaultdict(collections.Counter)
    tot = collections.Counter()
    for b in benches:
        d = BENCH / "benchmarks" / b
        tier = json.loads((d / "card.json").read_text()).get("headline_tier")
        _, syn = score.read_run(d / (sys.argv[sys.argv.index("--synid") + 1] if "--synid" in sys.argv else SYNID))
        _, jev = score.read_run(d / (sys.argv[sys.argv.index("--jev") + 1].replace("{bench}", b) if "--jev" in sys.argv else LLM))
        _, jev836 = score.read_run(d / JEV)
        for i, c in score.read_cases(d).items():
            if (tier and c.get("tier") != tier) or i not in M:
                continue
            a = syn.get(i) or []
            C = candidates(c["filename"] or "")
            right = lambda lang: score.outcome(c, [lang]) == "right"
            named = len(a) == 1 and a[0] != "Text"
            S = a[0] if named else None
            in_c = named and any(keys([S]) & keys([x]) for x in C)
            grp = "N" if not C else "U" if len(C) == 1 else "M"
            case = grp + (("1" if (in_c or grp == "N") else "2") if named else ("2" if grp == "N" else "3"))
            jr = score.outcome(c, jev.get(i)) == "right"
            ps = parse(i, S) if named else None
            # step 2: is Synid's answer kept?
            keep = named and (in_c or not C) and not (ps == "errors" and grp != "U")
            if named and not in_c and C and ps == "strict":
                keep = True  # a clash, but a strict grammar confirms Synid
            pool = list(dict.fromkeys([*C, *(a if len(a) > 1 else [])]))
            left = [x for x in pool if parse(i, x) in ("strict", "clean")]
            if keep:
                step, label_right = "synid", right(S)
            elif len(left) == 1:
                step, label_right = "tree-sitter", right(left[0])
            else:
                step, label_right = "llm", jr
            if step == "llm" and pool:
                opts = pool + ([S] if named and not in_c else [])
                routes.write(json.dumps({"bench": b, "case_id": i, "sha1_git": c["sha1_git"], "filename": c["filename"],
                                         "case": case, "options": opts, "eliminated": [x for x in opts if eliminated(i, x)],
                                         "parse": {x: parse(i, x) for x in opts},
                                         "truth": [x for x in opts if right(x)]}, ensure_ascii=False) + "\n")
            t = T[case]
            t["n"] += 1
            t[step] += 1
            t[step + ":right"] += label_right
            t["right"] += label_right
            t["synid_right"] += named and right(S)
            if step == "llm":  # what the file gets if the LLM is not asked: Synid's answer, if any
                t["llm:fallback"] += named and right(S)
            t["validated"] += keep and ps in ("strict", "clean")
            t["validated:right"] += keep and ps in ("strict", "clean") and right(S)
            tot[step] += 1; tot[step + ":right"] += label_right; tot["n"] += 1; tot["right"] += label_right
            tot["synid_alone"] += named and right(S); tot["jev_alone"] += jr
            tot["jev836_alone"] += score.outcome(c, jev836.get(i)) == "right"
            # attribution: every file not settled, rightly, without the LLM
            if step != "llm" and label_right:
                continue
            truth = [x for x in pool if right(x)]
            if not C:
                cause = "no candidate"
            elif step == "synid":
                cause = "synid kept"
            elif not truth:
                cause = "mapping misses"
            elif all(parse(i, x) == "none" for x in truth):
                cause = "no grammar"
            elif len(left) > 1:
                cause = "several parse"
            elif step == "tree-sitter":
                cause = "loose parse"
            elif not any(parse(i, x) in ("strict", "clean") for x in truth):
                cause = "own errors"
            else:
                cause = "several parse"
            L = loss[cause]
            L["n"] += 1; L["llm_right"] += step == "llm" and label_right; L["wrong"] += not label_right
            L["llm"] += step == "llm"; L[case] += 1
            if cause == "no grammar":
                L["lang:" + c["expected"]] += 1

    routes.close()
    n = tot["n"]
    R = []
    w = R.append
    w("# The workflow on synid-bench: what each step decides, and where the losses are\n")
    w(f"*{n:,} headline cases; Synid 48c3c45; LLM step: Jev's stored answers among the languages of the file's extension, "
      f"else over 2,140 languages (synid-bench's `jev-cascade-wide`); grammars: every verdict but permissive, broken and "
      f"unmeasured; content check: " + (f"a clean parse needs at least {K} kinds of named nodes" if K else "off")
      + ". Generated by `bench/ts_pipeline.py`. In-sample; the benchmark's mix is not the archive's.*\n")
    w("## The whole pipeline\n")
    w("| | files | right |\n|---|---:|---:|")
    w(f"| Synid alone | {n:,} | {pct(tot['synid_alone'], n)} |")
    w(f"| Jev alone, over Linguist's 836 languages (an LLM for every file) | {n:,} | {pct(tot['jev836_alone'], n)} |")
    w(f"| Jev alone, among the extension's candidates, else 2,140 languages (an LLM for every file) | {n:,} | {pct(tot['jev_alone'], n)} |")
    w(f"| **The workflow** | {n:,} | **{pct(tot['right'], n)}** |")
    for s, lbl in (("synid", "settled by Synid's answer"), ("tree-sitter", "settled by tree-sitter"), ("llm", "sent to the LLM")):
        w(f"| … {lbl} | {tot[s]:,} ({pct(tot[s], n)}) | {pct(tot[s + ':right'], tot[s])} |")
    # cost against accuracy: the LLM added case by case, the most profitable first
    base = tot["synid:right"] + tot["tree-sitter:right"] + sum(T[k]["llm:fallback"] for k, _, _ in CASES)
    steps = sorted(((T[k]["llm:right"] - T[k]["llm:fallback"], T[k]["llm"], k, g, s_) for k, g, s_ in CASES if T[k]["llm"]),
                   key=lambda x: -x[0] / x[1])
    usd = lambda calls: f"{calls / n * 1e6 * 0.0002:,.0f}"  # Jev: about $1 per 1,000 files at 5 calls a file
    w("\n## Cost against accuracy\n")
    w("The LLM is the only step paid per file. Below it is added one case at a time, where it gains most per call first. "
      "Without the LLM, a file that would go to it keeps Synid's answer if there is one. Dollars: for a million files, at "
      "Jev's price ($0.0002 a call), with one call a file when it chooses among an extension's candidates and five when "
      "it has to search a long list (ten for the 2,140 languages).\n")
    w("| LLM asked for | files sent to the LLM | right | gain per 100 calls | $ per million files (1 call) | (5 calls) |\n|---|---:|---:|---:|---:|---:|")
    w(f"| nothing: Synid, the mapping and tree-sitter only | 0 % | {pct(base, n)} | | 0 | 0 |")
    acc, calls = base, 0
    curve = [{"case": None, "calls": 0, "right": base}]
    for gain, k_calls, k, g, s_ in steps:
        acc += gain; calls += k_calls
        curve.append({"case": k, "calls": calls, "right": acc, "gain_per_100": round(100 * gain / k_calls)})
        w(f"| + {g}, {s_} | {pct(calls, n)} | {pct(acc, n)} | {100 * gain / k_calls:+.0f} | {usd(calls)} | {usd(5 * calls)} |")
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
    order = sorted(CAUSES, key=lambda c: -loss[c[0]]["n"])
    for key, label, lever in order:
        L = loss[key]
        if not L["n"]:
            continue
        top = ", ".join(f"{k} ({L[k]})" for k, _, _ in sorted(CASES, key=lambda c: -L[c[0]])[:2] if L[k])
        w(f"| {label} | {L['n']:,} | {pct(L['n'], n)} | {L['llm_right']:,} | {L['wrong']:,} | {top} | {lever} |")
    allL = sum(L["n"] for L in loss.values())
    w(f"| **total** | **{allL:,}** | {pct(allL, n)} | {sum(L['llm_right'] for L in loss.values()):,} | {sum(L['wrong'] for L in loss.values()):,} | | |")
    if also or "--synid" in sys.argv or "--jev" in sys.argv:
        print(f"with {also}: workflow right {pct(tot['right'], n)}; tree-sitter settles {tot['tree-sitter']} → {pct(tot['tree-sitter:right'], tot['tree-sitter'])}; "
              f"LLM for {pct(tot['llm'], n)}; no-grammar losses {loss['no grammar']['n']}; Synid alone {pct(tot['synid_alone'], n)}; LLM alone {pct(tot['jev_alone'], n)}; LLM step right {pct(tot['llm:right'], tot['llm'])}; "
              f"no LLM at all {pct(tot['synid:right'] + tot['tree-sitter:right'] + sum(T[k]['llm:fallback'] for k, _, _ in CASES), n)}")
        return
    json.dump({"kinds": K, "n": n, "total": tot, "cases": T, "losses": loss, "curve": curve,
               "causes": [{"key": k, "label": l, "lever": v} for k, l, v in CAUSES]}, open(OUT / "pipeline.json", "w"), indent=1)
    (OUT / "PIPELINE.md").write_text("\n".join(R) + "\n")
    print("\n".join(R))


if __name__ == "__main__":
    main()
