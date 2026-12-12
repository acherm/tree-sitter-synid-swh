#!/usr/bin/env python3
"""Write the figures of docs/WORKFLOW.md and docs/SELF_IMPROVEMENT.md from out/pipeline.json
(ts_pipeline.py): everything between `<!-- gen:NAME -->` and `<!-- /gen -->` is replaced, the
rest of those pages is written by hand."""
import json, re
import paths
from ts_analyze import OUT

ROLE = {
    "U1": ("validates; no gain on the label — the ground for parsing everything", "not needed"),
    "U2": ("the clash says Synid is wrong; a parse of the extension's language says who is right", "needed otherwise"),
    "U3": ("tests the extension's only language", "needed otherwise"),
    "M1": ("**key**: narrows the set and checks Synid's pick; errors send the file on", "on doubt only"),
    "M2": ("**key**: narrows the set, with the content check", "needed otherwise"),
    "M3": ("**key, capped by coverage**: narrows the set", "needed otherwise"),
    "N1": ("**key as a refuter**: errors under the claimed language's grammar send the file on", "when refuted"),
    "N2": ("none: no grammar to pick", "always, and weak"),
}
NAMES = {"U1": ("one language", "names it"), "U2": ("one language", "names another"), "U3": ("one language", "gives none"),
         "M1": ("several", "names one of them"), "M2": ("several", "names one outside"), "M3": ("several", "gives none, or several"),
         "N1": ("none", "names a language"), "N2": ("none", "gives none")}
STEP = {"U3": "+ single-language extension, Synid gives none", "M3": "+ ambiguous extension, Synid gives none",
        "M2": "+ ambiguous extension, Synid names a language outside it", "U2": "+ single-language extension, Synid names another",
        "N1": "+ no candidate, Synid's language refuted by its grammar", "N2": "+ no candidate, Synid gives none",
        "M1": "+ ambiguous extension, Synid's pick refuted by its grammar"}


def main():
    d = json.load(open(OUT / "pipeline.json"))
    n, tot, T, L = d["n"], d["total"], d["cases"], d["losses"]
    p = lambda a, b, nd=0: f"{100 * a / b:.{nd}f} %" if b else "—"
    g = lambda t, k: t.get(k, 0)
    wf, calls = p(tot["right"], n, 1), p(tot["llm"], n)
    gen = {}
    gen["tldr"] = (f"On a held-out quarter of synid-bench, this workflow is right on {wf} of the files while asking an LLM for {calls} of them. "
                   f"Synid alone is right on {p(tot['synid_alone'], n, 1)}; Jev asked for every file, on {p(tot['jev_alone'], n, 1)} "
                   f"when it chooses among the extension's candidates and {p(tot['jev836_alone'], n, 1)} over Linguist's 836 languages. "
                   f"With no LLM at all the workflow reaches {p(d['curve'][0]['right'], n, 1)}.")

    def box(k):
        t = T[k]
        sy = f" · Synid right {p(g(t, 'synid_right'), t['n'])}" if k in ("U1", "U2", "M1", "M2", "N1") else ""
        return f"{p(t['n'], n)}{sy}"
    ts = lambda k: f"{p(g(T[k], 'tree-sitter'), T[k]['n'])}: right {p(g(T[k], 'tree-sitter:right'), g(T[k], 'tree-sitter'))}"
    val = lambda k: f"{p(g(T[k], 'validated'), T[k]['n'])}: right {p(g(T[k], 'validated:right'), g(T[k], 'validated'))}"
    llm = lambda k: f"right {p(g(T[k], 'llm:right'), g(T[k], 'llm'))}"
    sent = lambda k: p(g(T[k], "llm"), T[k]["n"])
    gen["diagram"] = f'''```mermaid
flowchart LR
    F(["File: name + bytes"]) --> Q{{"How many languages<br/>does the extension propose?"}}

    Q -->|"one"| U
    Q -->|"several"| M
    Q -->|"none"| N

    subgraph U["One language: no ambiguity"]
        direction LR
        U1["Synid names it<br/>{box('U1')}"] --> U1t["validate; label unchanged<br/>parses {val('U1')}"]:::ts --> U1k["label stands<br/>no LLM"]:::keep
        U2["Synid names another<br/>{box('U2')}"] --> U2t["test the extension's language<br/>parses {ts('U2')}"]:::ts --> U2l["LLM otherwise<br/>{llm('U2')}"]:::llm
        U3["Synid gives none<br/>{box('U3')}"] --> U3t["test the extension's language<br/>parses {ts('U3')}"]:::ts --> U3l["LLM otherwise<br/>{llm('U3')}"]:::llm
    end

    subgraph M["Several languages: an ambiguous extension"]
        direction LR
        M1["Synid names one of them<br/>{box('M1')}"]:::prio --> M1t["narrow the set, check Synid's pick<br/>parses {val('M1')}"]:::ts --> M1l["LLM on doubt, {sent('M1')}<br/>{llm('M1')}"]:::llm
        M2["Synid names one outside<br/>{box('M2')}"] --> M2t["narrow the set<br/>one left {ts('M2')}"]:::ts --> M2l["LLM otherwise<br/>{llm('M2')}"]:::llm
        M3["Synid gives none, or several<br/>{box('M3')}"] --> M3t["narrow the set<br/>one left {ts('M3')}"]:::tsprio --> M3l["LLM otherwise<br/>{llm('M3')}"]:::llm
    end

    subgraph N["No candidate: extension unknown or absent"]
        direction LR
        N1["Synid names a language<br/>{box('N1')}"]:::prio --> N1t["check the claim<br/>refuted for {sent('N1')}"]:::ts --> N1l["LLM when refuted<br/>{llm('N1')}"]:::llm
        N2["Synid gives none<br/>{box('N2')}"]:::prio --> N2t["no grammar to pick"]:::ts --> N2l["LLM<br/>{llm('N2')}"]:::llm
    end

    classDef ts fill:#cce3fd,stroke:#257de0,color:#191919
    classDef tsprio fill:#cce3fd,stroke:#dc3c3d,stroke-width:4px,color:#191919
    classDef llm fill:#fde2cf,stroke:#f47230,color:#191919
    classDef keep fill:#cdeed2,stroke:#0aac23,color:#191919
    classDef prio stroke:#dc3c3d,stroke-width:4px
```'''
    rows = ["| the extension proposes | Synid | files | Synid right | tree-sitter's role | settled by tree-sitter | sent to the LLM | workflow right |",
            "|---|---|---:|---:|---|---:|---:|---:|"]
    for k, (e, s) in NAMES.items():
        t = T[k]
        st = (f"{p(g(t, 'validated'), t['n'])} validated" if k == "U1" else p(g(t, "tree-sitter"), t["n"]) if g(t, "tree-sitter") else "—")
        rows.append(f"| {e} | {s} | {p(t['n'], n)} | {p(g(t, 'synid_right'), t['n']) if k in ('U1', 'U2', 'M1', 'M2', 'N1') else '—'} | "
                    f"{ROLE[k][0]} | {st} | {p(g(t, 'llm'), t['n'])} ({ROLE[k][1]}) | {p(t['right'], t['n'])} |")
    gen["cases"] = "\n".join(rows)
    gen["pipeline"] = "\n".join([
        "| | files | right |", "|---|---:|---:|",
        f"| Synid alone | 100 % | {p(tot['synid_alone'], n, 1)} |",
        f"| Jev alone, over Linguist's 836 languages | 100 % | {p(tot['jev836_alone'], n, 1)} |",
        f"| Jev alone, among the extension's candidates (else 2,140 languages) | 100 % | {p(tot['jev_alone'], n, 1)} |",
        f"| **The workflow** | 100 % | **{wf}** |",
        f"| … settled by Synid's answer | {p(tot['synid'], n, 1)} | {p(tot['synid:right'], tot['synid'], 1)} |",
        f"| … settled by tree-sitter | {p(tot['tree-sitter'], n, 1)} | {p(tot['tree-sitter:right'], tot['tree-sitter'], 1)} |",
        f"| … sent to the LLM | {p(tot['llm'], n, 1)} | {p(tot['llm:right'], tot['llm'], 1)} |"])
    cost = ["| LLM asked for | files sent to the LLM | right | gain per 100 calls |", "|---|---:|---:|---:|",
            f"| nothing: Synid, the mapping and tree-sitter only | 0 % | {p(d['curve'][0]['right'], n, 1)} | |"]
    for c in d["curve"][1:]:
        cost.append(f"| {STEP[c['case']]} | {p(c['calls'], n, 1)} | {p(c['right'], n, 1)} | {c['gain_per_100']:+d} |")
    cost.append(f"| every file (Jev alone, among candidates) | 100 % | {p(tot['jev_alone'], n, 1)} | |")
    gen["cost"] = "\n".join(cost)
    usd = lambda c: f"${c / n * 1e6 * 0.0002:,.0f}"
    knee = next(c for c in d["curve"] if c["calls"] / n >= 0.12)
    gen["costnote"] = (f"At Jev's price (about $0.0002 a call), a million files cost $200 with one call each and $1,000 with five. "
                       f"The workflow costs {usd(tot['llm'])} to {usd(5 * tot['llm'])} for {wf} right; stopping after the cases that gain most "
                       f"({p(knee['calls'], n)} of files), {usd(knee['calls'])} to {usd(5 * knee['calls'])} for {p(knee['right'], n, 1)}. "
                       f"One call when the LLM chooses among a few candidates, more when it must search a long list.")
    order = sorted(d["causes"], key=lambda c: -L.get(c["key"], {}).get("n", 0))
    lo = ["| # | cause | files | LLM calls it costs | the LLM rescues | still wrong | who can act |", "|---:|---|---:|---:|---:|---:|---|"]
    for r, c in enumerate(order, 1):
        x = L.get(c["key"])
        if x and x.get("n"):
            lo.append(f"| {r} | {c['label']} | {p(x['n'], n, 1)} | {x['llm']:,} | {x['llm_right']:,} | {x['wrong']:,} | {c['lever']} |")
    gen["losses"] = "\n".join(lo)
    gen["indicators"] = "\n".join([
        "| indicator | today |", "|---|---:|",
        f"| workflow right | {wf} |", f"| files sent to the LLM | {p(tot['llm'], n, 1)} |",
        f"| right with no LLM at all | {p(d['curve'][0]['right'], n, 1)} |",
        f"| right with an LLM for about {p(knee['calls'], n)} of files | {p(knee['right'], n, 1)} |",
        f"| settled by tree-sitter, and right | {p(tot['tree-sitter'], n, 1)}, {p(tot['tree-sitter:right'], tot['tree-sitter'], 1)} |",
        f"| files not settled rightly without an LLM | {p(sum(x.get('n', 0) for x in L.values()), n, 1)} |"])

    # the loop's log, in brief
    logp = paths.RESULTS / "loop_log.jsonl"
    rows = [json.loads(l) for l in open(logp)] if logp.exists() else []
    props = list({(r["agent"], r["proposal"]): r for r in rows if r["agent"] != "loop"}.values())
    runs = [r for r in rows if r["agent"] == "loop"]
    lam = rows[0]["lambda"] if rows else 0.1
    lp = [f"The loop proposes on the development half, decides on the validation quarter, and reports on the test quarter. "
          f"Its target is one number, the utility: the share of files labelled rightly minus {lam} × the share sent to the LLM "
          f"(a point of accuracy is worth {1 / lam:.0f} points of LLM calls; a setting). A change to the pipeline is accepted if the "
          "utility rises on both; a grammar, if on the validation quarter it parses at least 70 % of its language's files and at "
          "most 2 % of the others, and the utility does not fall. A gain that the validation quarter has no file to confirm is "
          "left pending, for an expert.", ""]
    if props:
        import collections
        c = collections.Counter((r["agent"], r["decision"]) for r in props)
        lp += [f"So far: {len(props)} proposals ([results/LOOP.md](../results/LOOP.md)).", "",
               "| agent | accepted | pending | rejected |", "|---|---:|---:|---:|"]
        for a_ in sorted({r["agent"] for r in props}):
            lp.append(f"| {a_} | {c[(a_, 'accepted')]} | {c[(a_, 'pending')]} | {c[(a_, 'rejected')]} |")
        acc = [r["proposal"] for r in props if r["decision"] == "accepted"]
        lp += ["", "Accepted: " + ("; ".join(acc) if acc else "nothing yet") + "."]
    if len(runs) >= 2:
        a0, a1 = runs[0]["test"], tot
        lp += ["", f"On the test quarter, from the loop's first start to now: right {a0['right']} % → {100 * a1['right'] / n:.1f} %, "
                   f"files sent to the LLM {a0['llm']} % → {100 * a1['llm'] / n:.1f} %."]
    gen["loop"] = "\n".join(lp)

    planp = paths.RESULTS / "LOOP_PLAN.md"
    if planp.exists():  # the areas, and the first low-hanging fruits, from the loop's plan
        t = planp.read_text()
        areas = t[t.index("## Areas"):t.index("## Kinds of action")].split("\n", 2)[2].strip()
        low = t[t.index("## Low-hanging fruits"):t.index("## Every target")].split("\n", 2)[2].strip().split("\n")
        gen["plan"] = areas + "\n\nThe first low-hanging fruits (an attempt costs little):\n\n" + "\n".join(low[:10])
    else:
        gen["plan"] = ""

    for name in ("WORKFLOW.md", "SELF_IMPROVEMENT.md"):
        path = paths.ROOT / "docs" / name
        s = path.read_text()
        used = set()
        def sub(m):
            used.add(m.group(1))
            return f"<!-- gen:{m.group(1)} -->\n{gen[m.group(1)]}\n<!-- /gen -->"
        s = re.sub(r"<!-- gen:(\w+) -->.*?<!-- /gen -->", sub, s, flags=re.S)
        path.write_text(s)
        print(name, sorted(used))


if __name__ == "__main__":
    main()
