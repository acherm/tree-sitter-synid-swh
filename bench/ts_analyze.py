#!/usr/bin/env python3
"""Tree-sitter parse outcomes (out/, from ts_matrix.py) against synid-bench's labels,
Synid (48c3c45, default) and Jev (over Linguist's 836 languages, with the file name). Writes out/REPORT.md."""
import collections, glob, hashlib, json, os, sys
from pathlib import Path

import paths  # noqa: E402

BENCH = paths.SYNID_BENCH
sys.path.insert(0, str(BENCH / "tools"))
import score  # noqa: E402  (synid-bench's own scoring: names, aliases, outcome)

HERE = paths.WORK
OUT = HERE / "out"
SYNID, JEV = "baselines/48c3c45-default.jsonl", "entries/jev-linguist836-filename.jsonl"
FAR_MAX = 0.01  # a grammar is "strict" when it parses < 1 % of the files of other languages

# grammar → Linguist names, where the grammar's own name is not one (or an alias)
MANUAL = {
    "avro": ["Avro IDL"], "capnp": ["Cap'n Proto"], "embeddedtemplate": ["HTML+ERB", "EJS", "ERB"],
    "fsharp_signature": ["F#"], "glimmer": ["Handlebars"], "haskell_literate": ["Literate Haskell"],
    "jinja2": ["Jinja"], "ld": ["Linker Script"], "ocaml_interface": ["OCaml"], "ocamllex": ["OCaml"],
    "menhir": ["OCaml"], "po": ["Gettext Catalog"], "postgres": ["PLpgSQL", "SQL"], "qmljs": ["QML"],
    "robot": ["RobotFramework"], "sql_bigquery": ["SQL"], "tlaplus": ["TLA"], "wat": ["WebAssembly"],
    "requirements": ["Pip Requirements"], "markdown_inline": ["Markdown"], "souffle": ["Soufflé"],
    "vimdoc": ["Vim Help File"], "rtf": ["Rich Text Format"], "xresources": ["X Resources"],
    "pem": ["Public Key"], "debian": ["Debian Package Control File"], "hdl": ["Verilog"],
    "htmldjango": ["Jinja", "HTML+Django"], "embedded_perl": ["Mojolicious", "HTML+EPL"],
}

THIRD = {  # grammars built from repositories outside the pack → Linguist names
    "ibmi_rpgle@ibmi": ["RPGLE"], "ibmi_rpg400@ibmi": ["RPGLE"], "ibmi_cl@ibmi": ["CL"],
    "ibmi_cobol@ibmi": ["COBOL"], "COBOL@yutaro": ["COBOL"], "cobol@seidon": ["COBOL"],
    "crystal@clt": ["Crystal"], "mumps@janus": ["M"], "objectscript_routine@intersystems": ["M", "ObjectScript"],
    "magma@edgarcosta": ["Magma"], "mercury@nadia": ["Mercury"], "make@tsg": ["Makefile"], "golo": ["Golo"],
    "npy@synth": ["NumPy"],  # the NPY file format; NumPy code itself is Python (see results/refinements.json)
}
MANUAL.update(THIRD)
_loop = paths.RESULTS / "loop_grammars.json"  # grammars added by the loop: name → languages
if _loop.exists():
    MANUAL.update(json.loads(_loop.read_text()))


def complete_grammars(benches):
    """the grammars whose parses exist for every benchmark"""
    present = collections.Counter(os.path.basename(p)[:-6] for p in glob.glob(str(OUT / "bench-*" / "*.jsonl")))
    return sorted(g for g, n in present.items() if n == len(benches))


def keys(names):
    ks = {score.name_key(n) for n in names}
    return ks | {k for a in list(ks) for k in score.LINGUIST_NAMES.get(a, ())}


def split(case_id):
    """development (half of the files: verdicts, thresholds and every proposal are made on it), validation (a
    quarter: decides whether a proposal is kept), test (a quarter: reported, never used to decide)"""
    return ("dev", "dev", "validation", "test")[hashlib.sha1(case_id.encode()).digest()[1] % 4]


def fold(case_id):
    return hashlib.sha1(case_id.encode()).digest()[0] % 2


def pct(k, n):
    return f"{100 * k / n:.1f} %" if n else "—"


def main():
    benches = sorted(p.name for p in OUT.glob("bench-*"))
    grammars = complete_grammars(benches)
    gkeys = {g: keys(MANUAL.get(g, [g])) for g in grammars}

    cases, accept, synid, jev, size, headline = {}, {}, {}, {}, {}, set()
    for b in benches:
        cs = score.read_cases(BENCH / "benchmarks" / b)
        tier = json.loads((BENCH / "benchmarks" / b / "card.json").read_text()).get("headline_tier")
        _, s = score.read_run(BENCH / "benchmarks" / b / SYNID)
        _, j = score.read_run(BENCH / "benchmarks" / b / JEV)
        for i, c in cs.items():
            c["bench"] = b
            cases[i], accept[i] = c, keys(a for a in c["accept"].split(";") if a)
            synid[i], jev[i] = s.get(i), j.get(i)
            f = BENCH / "benchmarks" / b / "files" / c["sha1_git"]
            size[i] = paths.size_of(f, i)
            if not tier or c.get("tier") == tier:
                headline.add(i)

    # the matrix: M[case][grammar] = (status, n_error + n_missing, error_bytes, n_nodes, ms)
    M = collections.defaultdict(dict)
    status = collections.Counter()
    bad = collections.defaultdict(collections.Counter)  # grammar → hang/crash/timeout/skipped
    ms_total = 0.0
    for b in benches:
        for g in grammars:
            for line in open(OUT / b / (g + ".jsonl")):
                i, st, ne, nm, eb, nn, ms = json.loads(line)
                M[i][g] = (st, ne + nm, eb, nn, ms)
                status[st] += 1
                ms_total += ms
                if st in ("hang", "crash", "timeout", "skipped"):
                    bad[g][st] += 1
    ids = [i for i in cases if i in M]
    clean = {i: {g for g, r in M[i].items() if r[0] == "ok"} for i in ids}
    own = {i: {g for g in grammars if gkeys[g] & accept[i]} for i in ids}

    # per grammar: recall on its own language, false-accept rate on the others (overall and per fold)
    st = {g: collections.Counter() for g in grammars}
    for i in ids:
        f = fold(i)
        for g in grammars:
            if M[i][g][0] in ("empty", "skipped"):
                continue
            o, c = g in own[i], g in clean[i]
            st[g][("own" if o else "oth")] += 1
            st[g][("own_ok" if o else "oth_ok")] += c
            if not o:
                st[g][f"oth{f}"] += 1
                st[g][f"oth_ok{f}"] += c
    far = {g: st[g]["oth_ok"] / max(1, st[g]["oth"]) for g in grammars}
    # cross-fitting: the strict set used on a fold is chosen on the other fold
    strict = {f: {g for g in grammars
                  if st[g][f"oth_ok{1 - f}"] / max(1, st[g][f"oth{1 - f}"]) <= FAR_MAX} for f in (0, 1)}
    strict_all = {g for g in grammars if far[g] <= FAR_MAX}

    def ts_answer(i, among=None):
        """the languages of the strict grammars that parse the file cleanly → list of grammars"""
        gs = clean[i] & strict[fold(i)]
        if among is not None:
            gs = clean[i] & among
        return sorted(gs)

    def ts_outcome(i, gs):
        if not gs:
            return "none"
        langs = {frozenset(gkeys[g]) for g in gs}
        if len(langs) > 1:
            return "undecided"
        return "right" if gs[0] in own[i] else "wrong"

    def grammars_of(name):
        k = keys([name])
        return {g for g in grammars if gkeys[g] & k}

    R = []
    w = R.append
    n_pairs = sum(status.values())
    w("# Tree-sitter on synid-bench: parse success as evidence of the language\n")
    w(f"*{len(grammars)} grammars (tree-sitter-language-pack 2.1.0, and those built from other repositories) × {len(ids):,} files of {len(benches)} "
      f"benchmarks = {n_pairs:,} parses. Generated by `ts_analyze.py` from `out/`.*\n")
    w("## 1. What a parse returns\n")
    w("| outcome | pairs | share |\n|---|---:|---:|")
    names = {"ok": "clean (no ERROR, no MISSING node)", "err": "tree with errors",
             "timeout": "cancelled after 2 s", "hang": "process killed after 6 s",
             "crash": "process died (assertion, segfault)", "skipped": "skipped: the grammar had died 25 times on the benchmark",
             "empty": "0-byte file"}
    for k, v in status.most_common():
        w(f"| {names[k]} | {v:,} | {100 * v / n_pairs:.2f} % |")
    w(f"\nParse time, summed: {ms_total / 3.6e6:.1f} CPU-hours for the parses that returned "
      f"({ms_total / max(1, status['ok'] + status['err']):.1f} ms per parse on average).\n")
    w("Grammars that hung, crashed, timed out or were skipped:\n")
    w("| grammar | hang | crash | timeout | skipped |\n|---|---:|---:|---:|---:|")
    for g, c in sorted(bad.items(), key=lambda x: -sum(x[1].values()))[:25]:
        w(f"| {g} | {c['hang']} | {c['crash']} | {c['timeout']} | {c['skipped']} |")
    w(f"\n{len(bad)} of {len(grammars)} grammars had at least one such incident; "
      f"{sum(1 for c in bad.values() if c['hang'] or c['crash'])} hung or crashed at least once.\n")

    w("## 2. Permissive grammars\n")
    ncl = sorted(len(clean[i]) for i in ids if size[i])
    w(f"A file parses cleanly under {ncl[len(ncl) // 2]} grammars (median; "
      f"{ncl[len(ncl) // 10]}–{ncl[9 * len(ncl) // 10]} for the middle 80 %).\n")
    w("False-accept rate: the share of the files of *other* languages that a grammar parses cleanly.\n")
    buckets = [(0.5, "≥ 50 %"), (0.1, "10–50 %"), (0.01, "1–10 %"), (0.001, "0.1–1 %"), (-1, "< 0.1 %")]
    cnt = collections.Counter(next(lbl for t, lbl in buckets if far[g] >= t or t < 0) for g in grammars)
    w("| false-accept rate | grammars |\n|---|---:|")
    for _, lbl in buckets:
        w(f"| {lbl} | {cnt[lbl]} |")
    top = sorted(grammars, key=lambda g: -far[g])[:15]
    w("\nMost permissive: " + ", ".join(f"{g} ({100 * far[g]:.0f} %)" for g in top) + ".\n")
    w(f"**Strict grammars** (false-accept rate ≤ {100 * FAR_MAX:.0f} %): {len(strict_all)} of {len(grammars)}.\n")

    w("## 3. Coverage and recall\n")
    cov = [i for i in ids if own[i]]
    w(f"- {len(cov):,} of {len(ids):,} files ({pct(len(cov), len(ids))}) are in a language that has a grammar in the pack.")
    rec = [i for i in cov if own[i] & clean[i]]
    w(f"- Of those, {len(rec):,} ({pct(len(rec), len(cov))}) parse cleanly with their own grammar.")
    recs = [i for i in cov if own[i] & clean[i] & strict[fold(i)]]
    w(f"- {len(recs):,} ({pct(len(recs), len(cov))}) parse cleanly with their own grammar *and* that grammar is strict.\n")
    w("Per benchmark:\n")
    w("| benchmark | files | language has a grammar | own grammar clean (of covered) |\n|---|---:|---:|---:|")
    for b in benches:
        bi = [i for i in ids if cases[i]["bench"] == b]
        bc = [i for i in bi if own[i]]
        w(f"| {b} | {len(bi):,} | {pct(len(bc), len(bi))} | {pct(sum(1 for i in bc if own[i] & clean[i]), len(bc))} |")
    w("\nRecall of the grammars of the most frequent languages (own files parsed cleanly), and false accepts:\n")
    w("| grammar | own files | clean | false-accept rate |\n|---|---:|---:|---:|")
    for g in sorted(grammars, key=lambda g: -st[g]["own"])[:30]:
        w(f"| {g} | {st[g]['own']} | {pct(st[g]['own_ok'], st[g]['own'])} | {100 * far[g]:.2f} % |")

    w("\n## 4. Tree-sitter alone as an identifier\n")
    w("Answer: the language of the strict grammars that parse the file cleanly, when they agree on one "
      "language (strict set chosen on the other half of the files). Headline cases.\n")
    w("| benchmark | cases | right | wrong | several languages | no answer | precision of answers |\n|---|---:|---:|---:|---:|---:|---:|")
    tot = collections.Counter()
    for b in benches + ["all"]:
        bi = [i for i in ids if i in headline and (b == "all" or cases[i]["bench"] == b)]
        c = collections.Counter(ts_outcome(i, ts_answer(i)) for i in bi)
        w(f"| {b} | {len(bi):,} | {pct(c['right'], len(bi))} | {pct(c['wrong'], len(bi))} | "
          f"{pct(c['undecided'], len(bi))} | {pct(c['none'], len(bi))} | {pct(c['right'], c['right'] + c['wrong'])} |")
        if b == "all":
            tot = c
    w("\nPrecision of a single-language answer, by file size:\n")
    w("| size | answers | right |\n|---|---:|---:|")
    for lo, hi, lbl in [(1, 100, "< 100 bytes"), (100, 1000, "100 B – 1 kB"), (1000, 10000, "1–10 kB"), (10000, 1 << 60, "≥ 10 kB")]:
        c = collections.Counter(ts_outcome(i, ts_answer(i)) for i in ids if i in headline and lo <= size[i] < hi)
        w(f"| {lbl} | {c['right'] + c['wrong']:,} | {pct(c['right'], c['right'] + c['wrong'])} |")

    w("\n## 5. Tree-sitter as a check on Synid and Jev\n")
    w("When the identifier names one language that has a grammar: is its answer right more often when "
      "that grammar parses the file cleanly? Headline cases.\n")
    w("| identifier | its answer's grammar | cases | identifier right |\n|---|---|---:|---:|")
    conf = {}
    for label, ans in (("Synid 48c3c45", synid), ("Jev, Linguist's 836", jev)):
        t = collections.Counter()
        for i in ids:
            a = ans[i]
            if i not in headline or not a or len(a) != 1 or a[0] == "Text":
                continue
            gs = grammars_of(a[0])
            right = score.outcome(cases[i], a) == "right"
            if not gs:
                k = "none"
            elif gs & clean[i] & strict_all:
                k = "clean, strict"
            elif gs & clean[i]:
                k = "clean, permissive"
            else:
                k = "errors"
            t[k] += 1
            t[k + "/right"] += right
        conf[label] = t
        for k, lbl in (("clean, strict", "parses cleanly (strict grammar)"), ("clean, permissive", "parses cleanly (permissive grammar)"),
                       ("errors", "has errors"), ("none", "no grammar for that language")):
            w(f"| {label} | {lbl} | {t[k]:,} | {pct(t[k + '/right'], t[k])} |")

    w("\n## 6. Where Synid gives no language\n")
    absn = [i for i in ids if i in headline and score.outcome(cases[i], synid[i]) in ("text", "undecided", "none")]
    w(f"Synid answers `Text` (wrongly), several syntaxes or nothing on {len(absn):,} of the {len(headline):,} headline cases.\n")
    c = collections.Counter()
    for i in absn:
        a = synid[i] or []
        if len(a) > 1:  # several candidates: parse with their grammars only
            among = set().union(*(grammars_of(x) for x in a))
            o = ts_outcome(i, ts_answer(i, among)) if among else "none"
            c["cand/" + o] += 1
        else:
            c["text/" + ts_outcome(i, ts_answer(i))] += 1
        c["jev/" + score.outcome(cases[i], jev[i])] += 1
        c["cov"] += bool(own[i])
    w("| Synid's answer | tree-sitter | cases |\n|---|---|---:|")
    for k, lbl in (("text", "`Text` or nothing → strict grammars"), ("cand", "several candidates → their grammars")):
        for o in ("right", "wrong", "undecided", "none"):
            w(f"| {lbl} | {o} | {c[k + '/' + o]:,} |")
    w(f"\nOf these {len(absn):,} files, {c['cov']:,} are in a language with a grammar; Jev is right on {c['jev/right']:,}.\n")

    w("## 7. Cascades\n")
    w("Pooled over the headline cases. Tree-sitter step: strict grammars agreeing on one language "
      "(or Synid's candidates' grammars). Jev costs a paid call; the others do not.\n")

    def ts_step(i):
        a = synid[i] or []
        if len(a) > 1:
            among = set().union(*(grammars_of(x) for x in a))
            gs = ts_answer(i, among) if among else []
        else:
            gs = ts_answer(i)
        return ts_outcome(i, gs)

    H = [i for i in ids if i in headline]
    pol = collections.OrderedDict()
    for name in ("Synid alone", "Synid, then tree-sitter", "Synid, then Jev", "Synid, then tree-sitter, then Jev",
                 "Synid; tree-sitter vetoes; then Jev", "Jev alone"):
        right = calls = 0
        for i in H:
            so, jo = score.outcome(cases[i], synid[i]), score.outcome(cases[i], jev[i])
            answered = so in ("right", "wrong")
            if name == "Jev alone":
                right += jo == "right"; calls += 1; continue
            if name == "Synid; tree-sitter vetoes; then Jev" and answered:
                gs = grammars_of(synid[i][0])
                if gs and not (gs & clean[i]):  # Synid's language has a grammar and the file does not parse
                    answered = False
            if answered:
                right += so == "right"; continue
            if "tree-sitter" in name and "vetoes" not in name or name == "Synid; tree-sitter vetoes; then Jev":
                to = ts_step(i) if so not in ("right", "wrong") else "none"
                if to in ("right", "wrong"):
                    right += to == "right"; continue
            if "Jev" in name:
                right += jo == "right"; calls += 1
        pol[name] = (right, calls)
    w("| policy | right | Jev asked on |\n|---|---:|---:|")
    for name, (r, k) in pol.items():
        w(f"| {name} | {r:,}/{len(H):,} ({pct(r, len(H))}) | {pct(k, len(H))} |")

    # ── tree-sitter among the candidates of the file's extension (PL-ultimate-llm's mapping) ──
    data = json.loads((BENCH / "tools" / "data" / "pl_candidates.json").read_text())
    langs = data["languages"]

    def candidates(c):
        if c["filename"] in data["by_filename"]:
            return data["by_filename"][c["filename"]]
        parts, out = c["filename"].lower().split(".")[1:], []
        for k in range(len(parts)):
            for pid in data["by_ext"].get("." + ".".join(parts[k:]), []):
                if pid not in out:
                    out.append(pid)
        return out

    def cand_grammars(pid):
        l = langs[pid]
        k = keys([n for n in [l.get("linguist"), l.get("name"), *l.get("aliases", [])] if n])
        return {g for g in grammars if gkeys[g] & k}

    def cand_outcome(i):
        """→ (outcome, every candidate has a grammar); the answer: the only candidate whose grammar parses cleanly"""
        cand = candidates(cases[i])
        if len(cand) < 2:
            return None, False
        cg = {pid: cand_grammars(pid) for pid in cand}
        ok = [pid for pid in cand if cg[pid] & clean[i]]
        full = all(cg.values())
        if not ok:
            return "none", full
        if len(ok) > 1:
            return "undecided", full
        return ("right" if cg[ok[0]] & own[i] else "wrong"), full

    w("\n## 8. Tree-sitter among the candidates of the extension\n")
    w("The file's extension (or name) gives candidate languages (PL-ultimate-llm's mapping, as in the "
      "candidates + Jev cascade). Tree-sitter answers when exactly one candidate's grammar parses the file "
      "cleanly. Headline cases whose name has at least two candidates. The mapping's candidates for `.m`, "
      "`.rpgle`, `.cbl` and `.fsf` come from studies of those benchmarks.\n")
    w("| benchmark | cases with ≥ 2 candidates | right | wrong | several | none | precision | Synid right | Jev right |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    co = {i: cand_outcome(i) for i in H}
    for b in benches + ["all", "all, every candidate has a grammar"]:
        bi = [i for i in H if co[i][0] and (b.startswith("all") or cases[i]["bench"] == b)
              and (co[i][1] or "every" not in b)]
        if not bi:
            continue
        c = collections.Counter(co[i][0] for i in bi)
        sr = sum(score.outcome(cases[i], synid[i]) == "right" for i in bi)
        jr = sum(score.outcome(cases[i], jev[i]) == "right" for i in bi)
        w(f"| {b} | {len(bi):,} | {c['right']:,} | {c['wrong']:,} | {c['undecided']:,} | {c['none']:,} | "
          f"{pct(c['right'], c['right'] + c['wrong'])} | {pct(sr, len(bi))} | {pct(jr, len(bi))} |")
    w("\nAs a step between Synid and Jev (tree-sitter answers where Synid gives no language and exactly one "
      "candidate parses):\n")
    w("| policy | right | Jev asked on |\n|---|---:|---:|")
    for veto in (False, True):
        right = calls = 0
        for i in H:
            so, jo = score.outcome(cases[i], synid[i]), score.outcome(cases[i], jev[i])
            answered = so in ("right", "wrong")
            if veto and answered:
                gs = grammars_of(synid[i][0])
                if gs and not (gs & clean[i]):
                    answered = False
            if answered:
                right += so == "right"; continue
            if co[i][0] in ("right", "wrong"):
                right += co[i][0] == "right"; continue
            right += jo == "right"; calls += 1
        w(f"| Synid{'; tree-sitter vetoes' if veto else ''}; tree-sitter among candidates; then Jev | "
          f"{right:,}/{len(H):,} ({pct(right, len(H))}) | {pct(calls, len(H))} |")

    (OUT / "REPORT.md").write_text("\n".join(R) + "\n")
    print("\n".join(R))


if __name__ == "__main__":
    main()
