#!/usr/bin/env python3
"""Does tree-sitter's evidence help the LLM step? An experiment with Jev (paid: OpenRouter).

For the files the workflow sends to the LLM and that have candidate languages
(out/pipeline_routes.jsonl, written by ts_pipeline.py), Jev is asked three ways:

  full       the candidate languages of the extension (plus Synid's answer), `Text`, none
  narrowed   the same, minus the candidates that a reliable grammar fails to parse
  evidence   all the candidates, each described with what its grammar makes of the file

    ts_jev_arms.py [--limit N] [--workers 6]     → out/jev-arms/<arm>.jsonl (resumable), out/JEV_ARMS.md
                                                    out/jev-arms/<arm>/<bench>.jsonl (runs for ts_pipeline.py --jev)

`full` and `narrowed` are asked only where narrowing removes something (elsewhere they are the
same question); `evidence` everywhere. Needs OPENROUTER_API_KEY or ~/.openrouter_env, and
synid-bench's tools (the Decisions API client). The file's first 16,000 characters are sent."""
import collections, json, sys, threading
from concurrent.futures import ThreadPoolExecutor
import paths
from ts_analyze import BENCH, OUT, score, pct

sys.path.insert(0, str(BENCH / "tools"))
from jev_linguist import INSTRUCTIONS, MAX_CHARS, NONE, api_key, decide  # noqa: E402

TEXT = "Text"
DST = OUT / "jev-arms"
SAY = {"strict": "tree-sitter: its grammar parses this file without error",
       "clean": "tree-sitter: its grammar parses this file without error",
       "errors": "tree-sitter: its grammar leaves errors on this file",
       "none": "tree-sitter: no grammar to test it"}


def main():
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 6
    routes = [json.loads(l) for l in open(OUT / "pipeline_routes.jsonl")]
    cand = json.load(open(BENCH / "tools" / "data" / "pl_candidates.json"))["languages"]
    by_name = {}
    for pid, l in cand.items():
        by_name.setdefault(l.get("linguist") or l["name"], l)

    def describe(name, evidence=None):
        l = by_name.get(name)
        parts = [f"{name} — {(l and l['type']) or 'programming language'}"]
        if l and l["aliases"]:
            parts.append("also: " + ", ".join(l["aliases"][:4]))
        if l and l["extensions"]:
            parts.append("files: " + " ".join(l["extensions"][:5]))
        if evidence:
            parts.append(SAY[evidence])
        return "; ".join(parts)

    def question(r, arm):
        opts = r["options"]
        if arm == "narrowed":
            kept = [x for x in opts if x not in r["eliminated"]]
            opts = kept or opts
        crit = {x: describe(x, r["parse"][x] if arm == "evidence" else None) for x in opts}
        crit[TEXT] = "plain text, prose or data — not written in any of the languages above"
        crit[NONE] = "none of the options above fits this file"
        return crit

    key = api_key()
    DST.mkdir(exist_ok=True)
    lock = threading.Lock()
    results = {}
    for arm in ("full", "narrowed", "evidence"):
        todo = [r for r in routes if arm == "evidence" or r["eliminated"]]
        if limit:
            todo = todo[:limit]
        path = DST / f"{arm}.jsonl"
        done = {json.loads(l)["case_id"]: json.loads(l) for l in open(path)} if path.exists() else {}
        out = open(path, "a")

        def one(r):
            if r["case_id"] in done:
                return
            raw = (BENCH / "benchmarks" / r["bench"] / "files" / r["sha1_git"]).read_bytes().decode("utf-8", "replace")
            trunc = len(raw) > MAX_CHARS
            state = (f"Filename: {r['filename']}\n\nFile content{' [truncated to the first %d characters]' % MAX_CHARS if trunc else ''}:\n"
                     f"```\n{raw[:MAX_CHARS]}\n```")
            crit = question(r, arm)
            res = decide(state, {"language": {"type": "choice", "instructions": INSTRUCTIONS, "criteria": crit}}, key)
            ans = (res.get("answers") or {}).get("language") or {}
            ch = ans.get("choice")
            row = {"case_id": r["case_id"], "bench": r["bench"], "answer": None if ch in (None, NONE) else ch,
                   "choice": ch, "n_options": len(crit) - 2, "p": max((ans.get("probabilities") or {"": 0}).values()),
                   "cost": float((res.get("usage") or {}).get("cost") or 0)}
            with lock:
                done[r["case_id"]] = row
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()

        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(one, todo))
        out.close()
        results[arm] = done
        print(f"{arm}: {len(done)} answers, ${sum(x['cost'] for x in done.values()):.3f}", flush=True)
    if limit:
        return

    # ── scoring ──
    cases, stored = {}, {}
    for b in sorted({r["bench"] for r in routes}):
        d = BENCH / "benchmarks" / b
        cases.update(score.read_cases(d))
        stored.update(score.read_run(d / "entries" / "jev-cascade-wide.jsonl")[1])
    ok = lambda i, a: score.outcome(cases[i], [a] if isinstance(a, str) else a) == "right"
    R = []
    w = R.append
    cost = sum(x["cost"] for d in results.values() for x in d.values())
    calls = sum(len(d) for d in results.values())
    w("# Does tree-sitter's evidence help the LLM step?\n")
    w(f"*Jev (typesafe/jev-1.13, OpenRouter) on the {len(routes):,} files of synid-bench that the workflow sends to the LLM and "
      f"that have candidate languages; {calls:,} calls, ${cost:.2f}. Generated by `bench/ts_jev_arms.py`. Each file was asked "
      "once per arm; the model's answers can vary from a run to the next.*\n")
    sub = [r for r in routes if r["eliminated"]]
    w(f"## Where narrowing removes a candidate ({len(sub):,} files)\n")
    w("A candidate is removed when a grammar that parses at least 70 % of its language's files leaves errors on this file.\n")
    w("| arm | options, mean | right | the true language was removed |\n|---|---:|---:|---:|")
    lost = sum(1 for r in sub if set(r["truth"]) & set(r["eliminated"]))
    for arm, lbl in (("full", "full: every candidate"), ("narrowed", "narrowed: without the candidates that do not parse"),
                     ("evidence", "evidence: every candidate, with what its grammar says")):
        a = results[arm]
        k = [r for r in sub if r["case_id"] in a]
        w(f"| {lbl} | {sum(a[r['case_id']]['n_options'] for r in k) / max(1, len(k)):.1f} | "
          f"{pct(sum(ok(r['case_id'], a[r['case_id']]['answer']) for r in k), len(k))} | {lost if arm == 'narrowed' else '—'} |")
    w(f"| stored answer (synid-bench's jev-cascade-wide) | | {pct(sum(ok(r['case_id'], stored.get(r['case_id'])) for r in sub), len(sub))} | — |")
    w(f"\n## Every file sent to the LLM with candidates ({len(routes):,} files)\n")
    w("| arm | right |\n|---|---:|")
    ev = results["evidence"]
    k = [r for r in routes if r["case_id"] in ev]
    w(f"| evidence | {pct(sum(ok(r['case_id'], ev[r['case_id']]['answer']) for r in k), len(k))} |")
    w(f"| stored answer (jev-cascade-wide: candidates, then 2,140 languages when none fits) | {pct(sum(ok(r['case_id'], stored.get(r['case_id'])) for r in k), len(k))} |")
    w("\nBy case, evidence against the stored answer:\n")
    w("| case | files | evidence right | stored right |\n|---|---:|---:|---:|")
    for c in sorted({r["case"] for r in routes}):
        kc = [r for r in k if r["case"] == c]
        w(f"| {c} | {len(kc)} | {pct(sum(ok(r['case_id'], ev[r['case_id']]['answer']) for r in kc), len(kc))} | "
          f"{pct(sum(ok(r['case_id'], stored.get(r['case_id'])) for r in kc), len(kc))} |")
    w("\nBy what the evidence said of the true language (files where it is among the options):\n")
    w("| its grammar… | files | evidence right | stored right |\n|---|---:|---:|---:|")
    for st, lbl in (("strict", "parses"), ("clean", "parses"), ("errors", "leaves errors"), ("none", "does not exist")):
        kc = [r for r in k if r["truth"] and r["parse"][r["truth"][0]] == st]
        if st == "strict":
            continue
        if st == "clean":
            kc = [r for r in k if r["truth"] and r["parse"][r["truth"][0]] in ("strict", "clean")]
        w(f"| {lbl} | {len(kc)} | {pct(sum(ok(r['case_id'], ev[r['case_id']]['answer']) for r in kc), len(kc))} | "
          f"{pct(sum(ok(r['case_id'], stored.get(r['case_id'])) for r in kc), len(kc))} |")
    # runs for ts_pipeline.py --jev: the stored answers, replaced where an arm answered
    for arm, a in results.items():
        (DST / arm).mkdir(exist_ok=True)
        for b in sorted(p.name for p in (BENCH / "benchmarks").glob("bench-*")):
            _, run = score.read_run(BENCH / "benchmarks" / b / "entries" / "jev-cascade-wide.jsonl")
            with open(DST / arm / f"{b}.jsonl", "w") as f:
                f.write(json.dumps({"meta": {"label": f"jev-arm-{arm}", "name": f"Jev, arm {arm}, else jev-cascade-wide"}}) + "\n")
                for i, ans in run.items():
                    if i in a and a[i]["answer"] is not None:
                        ans = [a[i]["answer"]]
                    f.write(json.dumps({"case_id": i, "answer": ans}, ensure_ascii=False) + "\n")
    (OUT / "JEV_ARMS.md").write_text("\n".join(R) + "\n")
    print("\n".join(R))


if __name__ == "__main__":
    main()
