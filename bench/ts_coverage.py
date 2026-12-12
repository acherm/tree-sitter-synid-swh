#!/usr/bin/env python3
"""Which languages tree-sitter covers, how well, and which to cover next.

One row per language of PL-ultimate-llm's taxonomy that claims a file extension (Linguist's
languages and beyond). Joins: the taxonomy's extension ↔ language claims, the number of files
per extension in Software Heritage (swh_extensions_popularity), the grammars at hand (the pack,
third-party repositories built here, go-sitter-forest's catalogue, the grammar synthesized
here), repositories known but not tested (out/grammar_candidates.json), and what the parses of
synid-bench measured. Writes out/COVERAGE.csv and out/COVERAGE.md."""
import collections, csv, glob, gzip, json, os, re
from ts_analyze import BENCH, OUT, MANUAL, THIRD, keys, pct, score, split

import paths

PL = paths.PL_ULTIMATE_LLM / "data" / "derived"


REUSE = {  # a grammar that parses other languages than the one it is named after
    "xml": ["SVG", "XSLT", "Maven POM", "XML Property List", "Ant Build System", "XAML", "XSD", "WSDL"],
    "json": ["Jupyter Notebook", "JSON with Comments", "GeoJSON", "TopoJSON", "JSONLD", "Web App Manifest",
             "OASv2-json", "OASv3-json"],
    "yaml": ["OASv2-yaml", "OASv3-yaml", "MiniYAML"],
    "javascript": ["JSX"], "tsx": ["JSX"], "markdown": ["MDX"], "ini": ["HAProxy"],
}


def verdict(s, far):
    """one grammar's verdict from its counts on labelled files (the vocabulary of ts_classifier's mapping)"""
    n, ok, near = s["own"], s["own_ok"], s["own_near"]
    if s["dead"] and (n == 0 or ok / n < 0.5):
        return "broken"
    if far >= 0.5:
        return "permissive"
    if n < 3:
        return "unmeasured"
    if ok / n >= 0.7:
        return "good" if far <= 0.02 else "candidates"
    return "near" if (ok + near) / n >= 0.7 else "weak"


def origin(g):
    return ("synthesized" if g.split("@")[0] in {d.name for d in (paths.ROOT / "grammars").iterdir() if d.is_dir()} else "catalogue" if g.endswith("@forest")
            else "third-party" if "@" in g else "pack")


def main():
    benches = sorted(p.name for p in OUT.glob("bench-*"))
    present = collections.Counter(os.path.basename(p)[:-6] for p in glob.glob(str(OUT / "bench-*" / "*.jsonl")))
    grammars = sorted(g for g, n in present.items() if n == len(benches))  # complete runs only
    gkeys = {g: keys(THIRD.get(g) or MANUAL.get(g) or [g.split("@")[0]]) for g in grammars}
    reuse = {g: keys(v) for g, v in REUSE.items()}

    # ── the benchmark's measurements, per grammar ──
    cases = {}
    for b in benches:
        for i, c in score.read_cases(BENCH / "benchmarks" / b).items():
            c["bench"], c["keys"] = b, keys(a for a in c["accept"].split(";") if a)
            f = BENCH / "benchmarks" / b / "files" / c["sha1_git"]
            c["size"] = paths.size_of(f, i)
            cases[i] = c
    st = {g: collections.Counter() for g in grammars}
    dev = {g: collections.Counter() for g in grammars}  # the same counts on the development half only
    for b in benches:
        for g in grammars:
            for line in open(OUT / b / (g + ".jsonl")):
                i, s, ne, nm, eb, nn, ms = json.loads(line)
                if s == "empty":
                    continue
                c = cases[i]
                own = bool(gkeys[g] & c["keys"])
                if s in ("hang", "crash", "skipped"):
                    st[g]["dead"] += 1
                if s == "timeout":
                    st[g]["timeout"] += 1
                if s == "skipped":
                    continue
                st[g]["own" if own else "oth"] += 1
                if s == "ok":
                    st[g]["own_ok" if own else "oth_ok"] += 1
                elif own and s == "err" and eb <= 0.01 * max(1, c["size"]):
                    st[g]["own_near"] += 1
                if split(i) == "dev":
                    d = dev[g]
                    d["dead"] += s in ("hang", "crash")
                    d["own" if own else "oth"] += 1
                    if s == "ok":
                        d["own_ok" if own else "oth_ok"] += 1
                    elif own and s == "err" and eb <= 0.01 * max(1, c["size"]):
                        d["own_near"] += 1
                if own and b == "bench-linguist":
                    st[g]["ling"] += 1
                    st[g]["ling_ok"] += s == "ok"
    ext_path = paths.RESULTS / "external_measures.json"  # languages the benchmark has no file of
    for g, m in (json.load(open(ext_path)) if ext_path.exists() else {}).items():
        if g in st:
            st[g]["own"] += m["own"]; st[g]["own_ok"] += m["own_ok"]
            dev[g]["own"] += m["own"]; dev[g]["own_ok"] += m["own_ok"]
    far = {g: st[g]["oth_ok"] / max(1, st[g]["oth"]) for g in grammars}
    dfar = {g: dev[g]["oth_ok"] / max(1, dev[g]["oth"]) for g in grammars}
    json.dump({g: {**st[g], "far": far[g], "verdict": verdict(st[g], far[g]), "names": THIRD.get(g) or MANUAL.get(g) or [g.split("@")[0]],
                   "verdict_dev": verdict(dev[g], dfar[g]), "dev": {**dev[g], "far": dfar[g]}}
               for g in grammars}, open(OUT / "grammar_stats.json", "w"), indent=0)

    # ── the taxonomy: languages, names, extensions; Software Heritage's counts ──
    pls = {r["pl_id"]: r for r in csv.DictReader(open(PL / "pl_taxonomy" / "pl.csv"))}
    alias = collections.defaultdict(set)
    owners = collections.defaultdict(set)
    for r in csv.DictReader(open(PL / "pl_taxonomy" / "pl_alias.csv")):
        owners[r["alias"]].add(r["pl_id"])
    for a, pids in owners.items():
        if len(pids) == 1:  # an alias shared by several languages (Pygments' `modula2` on every `.mod` claimant) names none
            alias[next(iter(pids))].add(a)
    claims = collections.defaultdict(dict)  # pl → ext → strength
    claimants = collections.defaultdict(set)  # ext → pls claiming it as primary (Linguist's claims win)
    ling_claim = collections.defaultdict(set)
    for r in csv.DictReader(open(PL / "pl_taxonomy" / "ext_claim.csv")):
        e = r["ext"].lower()
        if r["strength"] == "primary" or e not in claims[r["pl_id"]]:
            claims[r["pl_id"]][e] = r["strength"]
        if r["strength"] == "primary":
            (ling_claim if r["source"] == "linguist" else claimants)[e].add(r["pl_id"])
    for e, ps in ling_claim.items():
        claimants[e] = ps
    pop = {}
    with gzip.open(PL / "swh_extensions_popularity.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            if r["extension"] in claimants or any(r["extension"] in c for c in ()):
                pop[r["extension"]] = int(r["total_occ"])
    ltype = {l["name"]: l["type"] for l in
             json.load(open(BENCH / "tools" / "data" / "linguist_languages_76f88c6.json"))["languages"]}
    in_bench_ling = collections.Counter()
    for c in cases.values():
        if c["bench"] == "bench-linguist":
            in_bench_ling[c["expected"]] += 1
    known = collections.defaultdict(list)  # repositories found but not built here
    found = OUT / "grammar_candidates.json"  # a search for repositories, done once: the snapshot in results/
    cand = json.load(open(found if found.exists() else paths.RESULTS / "grammar_candidates.json"))
    for e in cand["missing"] + cand["alternatives"]:
        for r in e["repos"]:
            known[e["language"]].append(r["url"])

    rows = []
    for pid, exts in claims.items():
        p = pls.get(pid)
        if not p:
            continue
        name = p["linguist_key"] or p["canonical_name"]
        lk = keys([n for n in {p["canonical_name"], p["linguist_key"], *alias[pid]} if n])
        gs = [g for g in grammars if gkeys[g] & lk]
        borrowed = [g for g in grammars if g in reuse and reuse[g] & lk and g not in gs]
        prim = sorted(e for e, s in exts.items() if s == "primary" and pid in claimants[e])
        swh = sum(pop.get(e, 0) for e in prim)
        share = sum(pop.get(e, 0) / max(1, len(claimants[e])) for e in prim)
        amb = max((len(claimants[e]) for e in prim), default=0)
        # best grammar: the highest clean rate on the language's files, strictness breaking ties
        def rank(g):
            s = st[g]
            return (s["own_ok"] / s["own"] if s["own"] else -1, -far[g])
        best = max(gs, key=rank) if gs else None
        s = st[best] if best else collections.Counter()
        n, ok, near = s["own"], s["own_ok"], s["own_near"]
        if not gs and borrowed:
            status = "parsed by another language's grammar (" + borrowed[0] + ")"
        elif not gs:
            repo = next((u for k, v in known.items() if keys([k.split(" (")[0].split(" / ")[0]]) & lk for u in v), "")
            status = "no grammar; a repository exists (untested)" if repo else "no grammar"
        elif far[best] >= 0.5:
            status = "permissive: the grammar accepts most files"
        elif n < 3:
            status = "grammar, not measured (fewer than 3 files)"
        elif s["dead"] and ok / n < 0.5:
            status = "broken: hangs or crashes"
        elif ok / n >= 0.7:
            status = "good" if far[best] <= 0.02 else "good among candidates (permissive)"
        elif (ok + near) / n >= 0.7:
            status = "near: small errors on its own files"
        else:
            status = "weak: fails most of its own files"
        rows.append({
            "language": name, "pl_id": pid, "type": ltype.get(p["linguist_key"], ""),
            "in_linguist": p["in_linguist"], "sources": p["source_count"], "bench_linguist_files": in_bench_ling.get(p["linguist_key"], 0),
            "primary_extensions": " ".join(prim), "max_claimants_per_extension": amb,
            "swh_files_primary_ext": swh, "swh_files_share": round(share),
            "grammars": " ".join(gs), "best_grammar": best or "", "origin": origin(best) if best else "",
            "own_files": n, "clean": ok, "within_1pct": near,
            "clean_rate": f"{ok / n:.2f}" if n else "", "false_accept_rate": f"{far[best]:.4f}" if best else "",
            "hang_or_crash": s["dead"], "timeouts": s["timeout"], "status": status,
            "known_repository": "" if gs else next((u for k, v in known.items()
                                                    if keys([k.split(" (")[0].split(" / ")[0]]) & lk for u in v), ""),
        })
    rows.sort(key=lambda r: -r["swh_files_share"])
    with open(OUT / "COVERAGE.csv", "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)

    R = []
    w = R.append
    fmt = lambda n: f"{n / 1e9:.2f} G" if n >= 1e9 else f"{n / 1e6:.1f} M" if n >= 1e6 else f"{n / 1e3:.0f} k"
    w("# Tree-sitter coverage of languages, and what to cover next\n")
    w(f"*{len(rows):,} languages of PL-ultimate-llm's taxonomy that claim a file extension; {len(grammars)} grammars "
      f"({', '.join(f'{n} {o}' for o, n in collections.Counter(origin(g) for g in grammars).most_common())}) "
      "measured on synid-bench. Files in Software Heritage: the count of the language's primary extensions "
      "(2026-06-04 export), split evenly when several languages claim an extension as primary. "
      "Generated by `ts_coverage.py`; every row is in `COVERAGE.csv`.*\n")
    order = ["good", "good among candidates (permissive)", "near: small errors on its own files",
             "weak: fails most of its own files", "broken: hangs or crashes",
             "permissive: the grammar accepts most files", "grammar, not measured (fewer than 3 files)",
             "no grammar; a repository exists (untested)", "no grammar", "parsed by another language's grammar"]
    tot = sum(r["swh_files_share"] for r in rows)
    w("## Summary\n")
    for scope, sel in (("All languages with an extension", rows),
                       ("Languages of bench-linguist", [r for r in rows if r["bench_linguist_files"]])):
        w(f"**{scope}** ({len(sel):,}):\n")
        w("| status | languages | share of Software Heritage files |\n|---|---:|---:|")
        t = sum(r["swh_files_share"] for r in sel)
        for s in order:
            x = [r for r in sel if r["status"].split(" (")[0] == s.split(" (")[0] and (r["status"] == s or "another" in s)]
            w(f"| {s} | {len(x):,} | {pct(sum(r['swh_files_share'] for r in x), t)} |")
        w("")
    for title, sel, cols in (
        ("No grammar, Linguist languages: the 40 most frequent in Software Heritage", lambda r: r["status"].startswith("no grammar") and r["type"], "repo"),
        ("No grammar, outside Linguist (at least two sources): the 25 most frequent", lambda r: r["status"].startswith("no grammar") and not r["type"] and int(r["sources"]) >= 2, "repo"),
        ("A grammar that is weak, broken or only near: the 40 most frequent", lambda r: r["status"].split(":")[0] in ("weak", "broken", "near"), "meas"),
        ("Permissive: the grammar accepts most files (a content check is needed, or parsing is pointless)", lambda r: r["status"].startswith("permissive"), "meas"),
        ("A grammar that was not measured: the 30 most frequent", lambda r: r["status"].startswith("grammar, not"), "none"),
    ):
        x = [r for r in rows if sel(r)][:40 if "40" in title else 30 if "30" in title else 25 if "25" in title else 60]
        w(f"## {title}\n")
        if cols == "repo":
            w("| language | type | primary extensions | files in Software Heritage | a repository exists |\n|---|---|---|---:|---|")
            for r in x:
                w(f"| {r['language']} | {r['type']} | {r['primary_extensions'][:40]} | {fmt(r['swh_files_share'])} | {r['known_repository'].replace('https://', '')} |")
        elif cols == "meas":
            w("| language | grammar | files in Software Heritage | own files | clean | within 1 % | false accepts | hang/crash | status |\n|---|---|---:|---:|---:|---:|---:|---:|---|")
            for r in x:
                w(f"| {r['language']} | {r['best_grammar']} | {fmt(r['swh_files_share'])} | {r['own_files']} | {r['clean']} | {r['within_1pct']} | {100 * float(r['false_accept_rate']):.1f} % | {r['hang_or_crash']} | {r['status'].split(':')[0]} |")
        else:
            w("| language | grammar | primary extensions | files in Software Heritage |\n|---|---|---|---:|")
            for r in x:
                w(f"| {r['language']} | {r['best_grammar']} | {r['primary_extensions'][:40]} | {fmt(r['swh_files_share'])} |")
        w("")
    (OUT / "COVERAGE.md").write_text("\n".join(R) + "\n")
    print("\n".join(R))


if __name__ == "__main__":
    main()
