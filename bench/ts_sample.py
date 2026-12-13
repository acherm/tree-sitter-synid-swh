#!/usr/bin/env python3
"""The workflow on real repositories, with no ground truth: a sample of the origins of Software
Heritage's popular-1k dataset (2025-05-18), cloned at their head.

    ts_sample.py synid     run Synid on sample/repos → sample/synid.json   (needs a Synid binary: $SYNID)
    ts_sample.py check     run ts_classifier's check on every file         → sample/check.jsonl, sample/claims.jsonl
    ts_sample.py report    → out/POPULAR1K.md

sample/repos.json lists the repositories and the commit of each (made once, by hand: 40 GitHub origins
drawn at random among the dataset's 900, those over 150 MB skipped). Files are read from the clones,
not from the archive: the same repositories, at a later date.

What can be measured without labels: how the files fall into the workflow's cases, what each step
would settle, how many files would go to the LLM, where Synid and the extension disagree, which
grammars fail on the language their extension says — and so, by volume of real files, what to
improve first."""
import collections, json, os, subprocess, sys
import paths
from ts_analyze import BENCH, OUT, keys, pct

S = paths.WORK / "sample"
PROPOSED = "--with-proposed" in sys.argv  # the mapping with the proposed base rules (ts_export.py --with-proposed)
TAG = "-proposed" if PROPOSED else ""
MAPPING = OUT / ("mapping-proposed.json" if PROPOSED else "mapping.json")
NOT_CODE = {"Text", "Image", "Binary", "Archive", "Font", "Audio", "Video", "PDF"}  # Synid's non-language answers
BINARY = NOT_CODE - {"Text"}  # … those that are kept whatever the extension proposes


def files():
    out = []
    for d, _, fs in os.walk(S / "repos"):
        for f in fs:
            p = os.path.join(d, f)
            if not os.path.islink(p):
                out.append(p)
    return sorted(out)


def cmd_synid():
    sys.path.insert(0, str(BENCH / "tools"))
    import run
    synid = os.environ.get("SYNID") or sys.exit("set $SYNID to a synid binary")
    (S / "synid" / "out").mkdir(parents=True, exist_ok=True)
    cfg = S / "synid" / "config.toml"
    cfg.unlink(missing_ok=True)  # recent versions ask before overwriting one, and would wait for an answer
    run.make_config(synid, cfg, (S / "synid" / "out").resolve(), set())
    p = subprocess.run([synid, "file", "--config", str(cfg), str(S / "repos")], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    ans, cur = {}, None  # a path line (older versions), or `path "name"` under its directory, then the list of syntaxes
    for line in p.stdout.splitlines():
        t = line.strip()
        if t.startswith("[") and cur:
            try:
                ans[os.path.relpath(cur, paths.WORK) if os.path.isabs(cur) else cur] = json.loads(t)
            except ValueError:
                pass
            cur = None
        elif t:
            cur = t.rsplit(' "', 1)[0] if t.endswith('"') else t
    v = subprocess.run(["git", "-C", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(synid)))), "log", "-1", "--format=%h %cs"],
                       capture_output=True, text=True).stdout.strip()
    json.dump({"synid": v or "unknown"}, open(S / "synid-version.json", "w"))
    json.dump(ans, open(S / "synid.json", "w"))
    print(len(ans), "answers")


def run_check(args, fs, chunk=400):
    """ts_indexer check over files, a process per chunk; a chunk whose process dies is retried file by file"""
    out = {}

    def call(part):
        lst = S / f"list-{os.getpid()}.txt"
        lst.write_text("\n".join(part) + "\n")
        try:
            p = subprocess.run([str(paths.BIN), "--registry-path", str(paths.WORK / "registry"), "check", "--mapping",
                                str(MAPPING), *args, "--files-from", str(lst)],
                               capture_output=True, text=True, timeout=120 + 3 * len(part))
        except subprocess.TimeoutExpired:
            return None
        return None if p.returncode else [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]

    for k in range(0, len(fs), chunk):
        part = fs[k:k + chunk]
        rs = call(part)
        if rs is None:
            rs = [r for f in part for r in (call([f]) or [{"file": f, "verdict": "process died", "evidence": []}])]
        for r in rs:
            out[r["file"]] = r
    return out


def cmd_check():
    ans = json.load(open(S / "synid.json"))
    key = lambda p: os.path.relpath(p, paths.WORK)
    fs = [f for f in files() if os.path.getsize(f) <= 1_000_000]
    res = run_check([], fs)
    with open(S / f"check{TAG}.jsonl", "w") as f:
        for r in res.values():
            f.write(json.dumps(r) + "\n")
    groups = collections.defaultdict(list)
    for p in fs:
        a = ans.get(key(p)) or []
        if len(a) == 1 and a[0] not in NOT_CODE:
            groups[a[0]].append(p)
    with open(S / f"claims{TAG}.jsonl", "w") as f:
        for claim, part in groups.items():
            for r in run_check(["--claim", claim], part).values():
                f.write(json.dumps({**r, "claim": claim}) + "\n")
    print(len(res), "files checked;", sum(map(len, groups.values())), "claims checked")


def cmd_report():
    meta = json.load(open(S / "repos.json"))
    ans = json.load(open(S / "synid.json"))
    synid_version = json.load(open(S / "synid-version.json"))["synid"] if (S / "synid-version.json").exists() else "of unknown version"
    key = lambda p: os.path.relpath(p, paths.WORK)
    allf = files()
    big = sum(1 for f in allf if os.path.getsize(f) > 1_000_000)
    chk = {r["file"]: r for r in map(json.loads, open(S / f"check{TAG}.jsonl"))}
    clm = {r["file"]: r for r in map(json.loads, open(S / f"claims{TAG}.jsonl"))}
    mapping = json.load(open(MAPPING))
    usable = {l for l, e in mapping["languages"].items() if e["grammars"][0]["verdict"] in ("good", "candidates", "near", "weak")}
    ext = lambda p: (os.path.splitext(p)[1].lower() or "(none)")
    PARSED = ("clean", "near")

    rows = []
    for p in chk:
        r = chk[p]
        C = [e["language"] for e in r["evidence"]]
        a = ans.get(key(p)) or []
        named = len(a) == 1 and a[0] not in NOT_CODE
        Sx = a[0] if named else None
        in_c = named and any(keys([Sx]) & keys([x]) for x in C)
        grp = "N" if not C else "U" if len(C) == 1 else "M"
        case = grp + (("1" if (in_c or grp == "N") else "2") if named else ("2" if grp == "N" else "3"))
        c = clm.get(p)
        s_out = next((e["outcome"] for e in (c or {}).get("evidence", []) if keys([e["language"]]) & keys([Sx or ""])), None)
        refuted = s_out in ("errors", "clean, with too little structure", "clean, without the required construct", "timeout")
        keep = named and (in_c or not C) and not (refuted and grp != "U")
        if named and not in_c and C and c and c["verdict"] == "clash, claim confirmed":
            keep = True
        if keep:
            step, label = "synid", Sx
        elif r["verdict"] == "decided":
            step, label = "tree-sitter", r["language"]
        elif not named and a and (a[0] in BINARY or (a[0] in NOT_CODE and not C)):
            step, label = "not code", a[0]  # Synid says binary; or text, and the extension proposes no language
        else:
            step, label = "llm", None
        rows.append({"p": p, "ext": ext(p), "case": case, "step": step, "label": label, "S": Sx, "C": C, "s_out": s_out,
                     "raw": a[0] if a else None, "verdict": r["verdict"],
                     "validated": bool(keep and s_out in PARSED), "refs": r.get("refinements") or (c or {}).get("refinements") or []})
    n = len(rows)
    R = []
    w = R.append
    w("# The workflow on real repositories: a sample of popular-1k\n")
    w(f"*{len(meta['picked'])} GitHub repositories drawn at random among the 900 of Software Heritage's `{meta['dataset']}` dataset "
      f"(those over 150 MB skipped: {len(meta['skipped'])}), cloned at their head: {len(allf):,} files, of which {n:,} of at most 1 MB are "
      f"analysed ({big} larger ones left out). Synid {synid_version}, default configuration; `ts_indexer check` with the registry and the "
      "mapping of this repository" + (", **with the proposed base rules** (`results/bases.json`)" if PROPOSED else "")
      + ". No ground truth: nothing here says who is right. Generated by `bench/ts_sample.py`.*\n")
    c = collections.Counter(r["step"] for r in rows)
    w("## What each step would settle\n")
    w("| | files | share |\n|---|---:|---:|")
    for k, lbl in (("synid", "Synid's answer is kept"), ("tree-sitter", "tree-sitter settles (one candidate parses)"),
                   ("not code", "not code: Synid says image or binary; or text, and the extension proposes no language"), ("llm", "sent to the LLM")):
        w(f"| {lbl} | {c[k]:,} | {pct(c[k], n)} |")
    val = sum(r["validated"] for r in rows)
    w(f"\nOf the {c['synid']:,} answers of Synid that are kept, {val:,} ({pct(val, c['synid'])}) are also validated by a parse.\n")
    names = {"U1": "one language; Synid names it", "U2": "one language; Synid names another", "U3": "one language; Synid gives none",
             "M1": "several; Synid names one of them", "M2": "several; Synid names one outside", "M3": "several; Synid gives none",
             "N1": "no candidate; Synid names a language", "N2": "no candidate; Synid gives none"}
    w("## The cases\n")
    w("| the extension proposes; Synid | files | share | kept | settled by tree-sitter | not code | to the LLM |\n|---|---:|---:|---:|---:|---:|---:|")
    for k, lbl in names.items():
        rs = [r for r in rows if r["case"] == k]
        cc = collections.Counter(r["step"] for r in rs)
        w(f"| {lbl} | {len(rs):,} | {pct(len(rs), n)} | {cc['synid']:,} | {cc['tree-sitter']:,} | {cc['not code']:,} | {cc['llm']:,} |")
    w("\nOn synid-bench the same cases weigh 38, 2, 2, 17, 5, 11, 14 and 12 %: the benchmark has far more ambiguity and "
      "unknown extensions than these repositories.\n")

    w("## Where Synid and the extension disagree\n")
    w("Synid names a language that the file's extension does not propose (on the benchmark, Synid is then right about one "
      "time in ten). What tree-sitter says of the extension's languages:\n")
    cl = [r for r in rows if r["case"] in ("U2", "M2")]
    g = collections.Counter((r["ext"], r["S"]) for r in cl)
    w("| extension | Synid says | files | the extension proposes | tree-sitter settles on |\n|---|---|---:|---|---|")
    for (e, s), k in g.most_common(25):
        rs = [r for r in cl if r["ext"] == e and r["S"] == s]
        d = collections.Counter(r["label"] for r in rs if r["step"] == "tree-sitter")
        w(f"| `{e}` | {s} | {k:,} | {', '.join(rs[0]['C'][:4])} | " + (", ".join(f"{l} ({v})" for l, v in d.most_common(2)) or "—") + " |")
    w(f"\n{len(cl):,} files in all ({pct(len(cl), n)}); tree-sitter settles {sum(r['step'] == 'tree-sitter' for r in cl):,} of them.\n")

    w("## Grammars on the language their extension says\n")
    w("Files where Synid names a language that the extension proposes: does that language's grammar parse them? "
      "By volume, this is the list of grammars to improve.\n")
    u1 = [r for r in rows if r["case"] in ("U1", "M1")]
    by = collections.defaultdict(list)
    for r in u1:
        by[r["S"]].append(r)
    w("| language | files | parsed | not parsed | no usable grammar | files not parsed, of all |\n|---|---:|---:|---:|---:|---:|")
    tab = []
    for lang, rs in by.items():
        ok = sum(r["s_out"] in PARSED for r in rs)
        none = sum(r["s_out"] in (None, "no grammar", "pointless", "unavailable") for r in rs)
        tab.append((len(rs) - ok - none, lang, len(rs), ok, none))
    for bad, lang, k, ok, none in sorted(tab, reverse=True)[:25]:
        w(f"| {lang} | {k:,} | {pct(ok, k)} | {bad:,} | {none:,} | {pct(bad, n)} |")
    nog = sorted(((none, lang) for bad, lang, k, ok, none in tab if none), reverse=True)[:20]
    w("\nLanguages of these files without a usable grammar: " + ", ".join(f"{l} ({v:,})" for v, l in nog) + ".\n")

    w("## Extensions the mapping does not know\n")
    un = collections.Counter(r["ext"] for r in rows if not r["C"])
    w(f"{sum(un.values()):,} files ({pct(sum(un.values()), n)}) have no candidate language. The most frequent: "
      + ", ".join(f"`{e}` ({v:,})" for e, v in un.most_common(30)) + ".\n")
    unl = collections.Counter(r["ext"] for r in rows if not r["C"] and r["step"] == "llm")
    w("Of those, sent to the LLM (Synid names a language that its grammar refutes, or nothing): "
      + ", ".join(f"`{e}` ({v:,})" for e, v in unl.most_common(20)) + ".\n")

    w("## What would go to the LLM\n")
    llm = [r for r in rows if r["step"] == "llm"]
    ce = collections.Counter(r["ext"] for r in llm)
    w(f"{len(llm):,} files ({pct(len(llm), n)}). By extension: " + ", ".join(f"`{e}` ({v:,})" for e, v in ce.most_common(25)) + ".\n")
    cc = collections.Counter(r["case"] for r in llm)
    w("By case: " + ", ".join(f"{names[k]} ({v:,})" for k, v in cc.most_common()) + ".\n")

    w("## Refinements\n")
    rf = collections.Counter(t for r in rows for t in r["refs"])
    py = sum(1 for r in rows if r["label"] == "Python")
    w(f"Of the {py:,} files settled as Python, the import query tags: " + (", ".join(f"{t} ({v})" for t, v in rf.most_common(15)) or "none") + ".\n")

    w("## What to improve first, by volume of real files\n")
    items = [(len(cl), "Synid's answers that the extension contradicts", "Synid (the clash rule), then tree-sitter or the LLM"),
             (sum(t[0] for t in tab), "files that their own language's grammar does not parse", "grammars of the head: " + ", ".join(l for _, l, *_ in sorted(tab, reverse=True)[:5])),
             (sum(t[4] for t in tab), "files of a language without a usable grammar", "grammars: " + ", ".join(l for _, l in nog[:5])),
             (sum(unl.values()), "files of an unknown extension that would go to the LLM", "the mapping: " + ", ".join(e for e, _ in unl.most_common(5))),
             (sum(1 for r in rows if r["case"] == "M3" and r["step"] == "llm"), "ambiguous extension, no answer from Synid, not settled by a parse", "grammars for the candidates; Synid")]
    w("| | files | share | who can act |\n|---|---:|---:|---|")
    for k, lbl, who in sorted(items, reverse=True):
        w(f"| {lbl} | {k:,} | {pct(k, n)} | {who} |")
    (OUT / f"POPULAR1K{TAG}.md").write_text("\n".join(R) + "\n")
    print("\n".join(R))


if __name__ == "__main__":
    {"synid": cmd_synid, "check": cmd_check, "report": cmd_report}[sys.argv[1] if len(sys.argv) > 1 else "report"]()
