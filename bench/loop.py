#!/usr/bin/env python3
"""The self-improving loop (docs/SELF_IMPROVEMENT.md), first version.

    loop.py status                         indicators per split, and the queue of targets (development half)
    loop.py plan                           the targets ranked by expected gain per effort → results/LOOP_PLAN.md
    loop.py auto [--budget E] [--orders K] the pipeline's settings, then the plan's targets by priority within a budget
                                           of effort; writes work orders for the K best grammars to synthesize
    loop.py order "<language>"             prepare a work order for a grammar agent (a person or an LLM)
    loop.py try grammar <symbol> <dir> --language "<language>" [--generate]
                                           build that grammar, parse the benchmark with it, accept or reject it
    loop.py report                         results/LOOP.md from results/loop_log.jsonl

The target is cost-effectiveness: utility = share of files labelled rightly − LAMBDA × share of files sent
to the LLM (LAMBDA = 0.1: one point of accuracy is worth ten points of LLM calls; --lambda to change it).

A proposal is made and measured on the development half. If it raises the utility there, the validation
quarter decides: accepted if it raises the utility there too. Rejected or accepted, it is logged. The test
quarter is only reported, before and after: nothing ever decides on it.

Agents in this version:
  policy    tries the settings of the pipeline (kinds of nodes a parse needs, which verdicts are run or confirm)
  mapping   proposes (extension, language) pairs seen at least twice among the development losses.
            A change of the mapping needs an expert's approval before release: accepted pairs are marked so.
  harvest   for a language whose losses come from a missing grammar and that has a known repository
            (results/grammar_candidates.json): fetch it, build it, parse the benchmark, judge it.
            A grammar is judged on its own job: accepted if, on the validation quarter, it parses at least
            70 % of its language's files and at most 2 % of the others, and the utility does not fall
  grammar   (not automatic) `order` writes what a grammar author needs — the development files of the language,
            a sample of other files — and `try grammar` judges the result the same way."""
import collections, datetime, glob, json, os, random, re, shutil, subprocess, sys
import paths
import ts_pipeline as tp
from ts_analyze import BENCH, OUT, keys, score

LOG = paths.RESULTS / "loop_log.jsonl"
POLICY = paths.RESULTS / "loop_policy.json"
GRAMMARS = paths.RESULTS / "loop_grammars.json"
LAMBDA = float(sys.argv[sys.argv.index("--lambda") + 1]) if "--lambda" in sys.argv else 0.1
EPS = 0.0002  # the smallest gain in utility that counts (2 files in 10,000)


def utility(ind):
    return ind["right"] - LAMBDA * ind["llm"]


def measure(policy):
    recs = tp.simulate(policy)
    return recs, {s: tp.indicators(recs, s) for s in tp.SPLITS}


def show(ind):
    return {k: round(100 * ind[k], 2) for k in ("right", "llm", "no_llm")}


def log(row):
    row = {"date": datetime.date.today().isoformat(), "lambda": LAMBDA, **row}
    with open(LOG, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def judge(agent, what, before, after, detail=None, needs_expert=False):
    """the acceptance rule → (accepted, row)"""
    d = {s: utility(after[s]) - utility(before[s]) for s in tp.SPLITS}
    if d["dev"] <= EPS:
        decision, why = "rejected", "no gain on the development half"
    elif d["validation"] > EPS:
        decision, why = "accepted", "gain on the development half, confirmed on the validation quarter"
    elif d["validation"] < -EPS:
        decision, why = "rejected", "gain on the development half, loss on the validation quarter"
    else:
        decision, why = "pending", "gain on the development half, no evidence on the validation quarter"
    row = log({"agent": agent, "proposal": what, "decision": decision, "why": why, "needs_expert": needs_expert,
               "gain": {s: round(100 * d[s], 3) for s in ("dev", "validation")},  # the test quarter is not looked at here
               "dev": {"before": show(before["dev"]), "after": show(after["dev"])},
               "validation": {"before": show(before["validation"]), "after": show(after["validation"])},
               **({"detail": detail} if detail else {})})
    print(f"  {decision:8} {agent}: {what}   dev {row['gain']['dev']:+.2f}, validation {row['gain']['validation']:+.2f}", flush=True)
    return decision == "accepted", row


def save(policy):
    POLICY.write_text(json.dumps({k: v for k, v in policy.items() if tp.DEFAULT.get(k) != v}, indent=1, ensure_ascii=False) + "\n")


# ── agents ──────────────────────────────────────────────────────────────────────────────────────────
def policy_agent(policy, before):
    """the best single change of a setting, by utility on the development half"""
    V = ["good", "candidates", "near", "weak", "unmeasured"]
    options = [("kinds", k) for k in (3, 4, 6, 8) if k != policy["kinds"]]
    for v in V:
        u = sorted(set(policy["usable"]) ^ {v}, key=V.index)
        if u:
            options.append(("usable", u))
    for st in (["good"], ["good", "candidates"], ["good", "candidates", "near"]):
        if st != policy["strict"]:
            options.append(("strict", st))
    best = None
    for k, v in options:
        p = {**policy, k: v}
        _, ind = measure(p)
        g = utility(ind["dev"]) - utility(before["dev"])
        if best is None or g > best[0]:
            best = (g, k, v, p, ind)
    return [(f"{best[1]} = {best[2]}", best[3], best[4], None, False)] if best and best[0] > EPS else []


def mapping_agent(policy, before, recs):
    """(extension, language) pairs that the development losses point to"""
    pairs = collections.Counter()
    for r in recs:
        if r["split"] == "dev" and r["cause"] in ("mapping misses", "no candidate") and r["ext"] and r["label"] != "Text":
            pairs[(r["ext"], r["label"])] += 1
    out = []
    for (ext, lang), n in pairs.most_common(80):
        if n < 2 or lang in policy["extensions"].get(ext, []):
            continue
        p = {**policy, "extensions": {**policy["extensions"], ext: policy["extensions"].get(ext, []) + [lang]}}
        _, ind = measure(p)
        out.append((f"{ext} may be {lang}", p, ind, {"development files": n}, True))
    return out


def language_queue(recs, causes=("no grammar", "own errors")):
    q = collections.Counter()
    for r in recs:
        if r["split"] == "dev" and r["cause"] in causes:
            q[r["label"]] += 1
    return q


def known_repositories():
    cand = json.load(open(paths.RESULTS / "grammar_candidates.json"))
    out = {}
    for e in cand["missing"] + cand["alternatives"]:
        for r in e["repos"]:
            if r.get("parser_c_committed"):
                out.setdefault(e["language"].split(" (")[0].split(" / ")[0], r["url"])
    return out


def register_grammar(name, languages):
    """counts of a grammar just parsed on the benchmark → grammar_stats.json (as ts_coverage.py computes them)"""
    from ts_coverage import verdict
    from ts_analyze import split
    gk = keys(languages)
    st, dev, val = collections.Counter(), collections.Counter(), collections.Counter()
    doubts = []  # files labelled with the language by a tool, not a person, that the grammar does not parse
    for d in sorted((BENCH / "benchmarks").glob("bench-*")):
        cases = score.read_cases(d)
        tier = json.loads((d / "card.json").read_text()).get("headline_tier")
        for line in open(OUT / d.name / (name + ".jsonl")):
            i, s, ne, nm, eb, nn, ms = json.loads(line)
            if s in ("empty", "skipped"):
                continue
            own = bool(gk & keys(a for a in cases[i]["accept"].split(";") if a))
            if own and tier and cases[i].get("tier") != tier:
                # a label that a tool gave (bench-smola's silver tier is Linguist's answer): not evidence
                # for or against a grammar — but a disagreement is worth an expert's look
                if s != "ok":
                    doubts.append(f"{d.name}: {cases[i]['filename']}")
                continue
            f = d / "files" / cases[i]["sha1_git"]
            near = own and s == "err" and eb <= 0.01 * max(1, paths.size_of(f, i))
            for c in (st, dev) if split(i) == "dev" else (st, val) if split(i) == "validation" else (st,):
                c["dead"] += s in ("hang", "crash")
                c["own" if own else "oth"] += 1
                c["own_ok" if own else "oth_ok"] += s == "ok"
                c["own_near"] += near
    far = lambda c: c["oth_ok"] / max(1, c["oth"])
    stats = json.load(open(OUT / "grammar_stats.json"))
    stats[name] = {**st, "far": far(st), "verdict": verdict(st, far(st)), "names": languages,
                   "verdict_dev": verdict(dev, far(dev)), "dev": {**dev, "far": far(dev)}}
    held = {**val, "far": far(val)}
    json.dump(stats, open(OUT / "grammar_stats.json", "w"), indent=0)
    g = json.loads(GRAMMARS.read_text()) if GRAMMARS.exists() else {}
    g[name] = languages
    GRAMMARS.write_text(json.dumps(g, indent=1, ensure_ascii=False) + "\n")
    tp._cache.clear()
    return {**stats[name], "validation": held, "doubts": doubts}


def add_grammar(name, directory, languages, generate=False):
    """build, parse every benchmark, record what clean trees contain → the grammar's counts"""
    py = sys.executable
    run = lambda *a: subprocess.run([py, *a], capture_output=True, text=True, cwd=paths.ROOT)
    for old in [*glob.glob(str(OUT / "bench-*" / (name + ".jsonl"))), str(paths.WORK / "out-tree" / (name + ".jsonl"))]:
        if os.path.exists(old):  # a new version of the grammar: parse again
            os.remove(old)
    p = run("bench/ts_extra.py", name, str(directory), *(["--generate"] if generate else []))
    if p.returncode:
        return None, (p.stderr.strip().splitlines() or ["build failed"])[-1][:200]
    p = run("bench/ts_matrix.py", "g:" + name)
    if not all((OUT / d.name / (name + ".jsonl")).exists() for d in (BENCH / "benchmarks").glob("bench-*")):
        return None, "the grammar did not complete every benchmark (hangs or crashes)"
    run("bench/ts_tree.py", "--child", name)
    return register_grammar(name, languages), None


def try_grammar(agent, name, directory, language, policy, before, generate=False):
    if name in policy.get("verdict_override", {}):  # a new version of a grammar rejected before: judged afresh
        policy = {**policy, "verdict_override": {k: v for k, v in policy["verdict_override"].items() if k != name}}
    st, err = add_grammar(name, directory, [language], generate)
    if err:
        log({"agent": agent, "proposal": f"grammar {name} for {language}", "decision": "rejected", "why": err})
        print(f"  rejected {agent}: grammar {name} for {language}   {err}", flush=True)
        return False, policy, before
    _, ind = measure(policy)
    d, v = st["dev"], st["validation"]
    # A grammar is judged on what it is for: does it parse its language, and nothing else, on files its author
    # never saw? The pipeline's utility must not fall, but one language moves it too little to decide.
    du = {s: utility(ind[s]) - utility(before[s]) for s in ("dev", "validation")}
    own, ok_, far = v.get("own", 0), v.get("own_ok", 0), v["far"]
    if st["verdict_dev"] not in ("good", "candidates"):
        decision, why = "rejected", f"on the development half its verdict is only: {st['verdict_dev']}"
    elif min(du.values()) < -EPS:
        decision, why = "rejected", "the pipeline's utility falls"
    elif own < 2:
        decision, why = "pending", "fewer than 2 files of its language on the validation quarter"
    elif ok_ / own >= 0.7 and far <= 0.02:
        decision, why = "accepted", "parses its language and little else on the validation quarter, and the utility does not fall"
    else:
        decision, why = "rejected", "does not hold on the validation quarter"
    log({"agent": agent, "proposal": f"grammar {name} for {language}", "decision": decision, "why": why,
         "gain": {s: round(100 * du[s], 3) for s in du},
         "dev": {"before": show(before["dev"]), "after": show(ind["dev"])},
         "validation": {"before": show(before["validation"]), "after": show(ind["validation"])},
         "detail": {"development": f"{d.get('own_ok', 0)} of {d.get('own', 0)} of its files, {100 * d['far']:.2f} % of the others",
                    "validation": f"{ok_} of {own} of its files, {100 * far:.2f} % of the others",
                    **({"tool-given labels it disagrees with (to check)": ", ".join(st["doubts"][:8])} if st["doubts"] else {})}})
    print(f"  {decision:8} {agent}: grammar {name} for {language}   dev {d.get('own_ok', 0)}/{d.get('own', 0)}, "
          f"validation {ok_}/{own}, others {100 * far:.2f} %", flush=True)
    ok = decision == "accepted"
    if not ok:  # keep the parses, never run the grammar
        policy = {**policy, "verdict_override": {**policy.get("verdict_override", {}), name: "rejected"}}
        return False, policy, before
    return True, policy, ind


def harvest_agent(policy, before, recs, limit, only=None):
    repos, done = known_repositories(), 0
    tried = {json.loads(l)["proposal"] for l in open(LOG)} if LOG.exists() else set()
    for lang, n in language_queue(recs, ("no grammar",)).most_common():
        if done >= limit:
            break
        if only and lang != only:
            continue
        url = next((u for k, u in repos.items() if keys([k]) & keys([lang])), None)
        if not url or any(f"for {lang}" in t and "grammar " in t for t in tried):
            continue
        done += 1
        slug = re.sub(r"[^a-z0-9]+", "-", lang.lower()).strip("-")
        src = paths.WORK / "extra-src" / "loop" / slug
        if not src.exists():
            p = subprocess.run(["git", "clone", "-q", "--depth", "1", url, str(src)], capture_output=True, text=True)
            if p.returncode:
                log({"agent": "harvest", "proposal": f"grammar for {lang} from {url}", "decision": "rejected", "why": "clone failed"})
                continue
        parsers = sorted((p for p in glob.glob(str(src / "**" / "src" / "parser.c"), recursive=True) if "node_modules" not in p), key=len)
        m = parsers and re.search(r"TSLanguage \*tree_sitter_(\w+)\(", open(parsers[0], errors="replace").read())
        if not m:
            log({"agent": "harvest", "proposal": f"grammar for {lang} from {url}", "decision": "rejected", "why": "no committed parser"})
            continue
        name = f"{m.group(1)}@loop"
        ok, policy, before = try_grammar("harvest", name, os.path.dirname(os.path.dirname(parsers[0])), lang, policy, before)
        if ok:
            save(policy)
    return policy, before


# ── planning: what to try first ────────────────────────────────────────────────────────────────────
# effort of one attempt, in rough units (1 ≈ seconds of compute and a glance by an expert; 5 ≈ a quarter of an
# hour of an LLM agent; 8 ≈ a change in a tool we do not own)
EFFORT = {"policy": 0.2, "mapping": 1, "harvest": 2, "query": 3, "synthesize": 5, "repair": 5, "synid": 8}
AGENT_OF = {"policy": "policy", "mapping": "mapping", "harvest": "harvest", "synthesize": "grammar", "repair": "grammar"}


def success_rates():
    """how often each kind of action has been accepted so far (pending counts half), smoothed: the loop's memory
    of what pays"""
    rows = [json.loads(l) for l in open(LOG)] if LOG.exists() else []
    last = {(r["agent"], r["proposal"]): r["decision"] for r in rows if r["agent"] != "loop"}
    n, ok = collections.Counter(), collections.Counter()
    for (agent, _), d in last.items():
        n[agent] += 1
        ok[agent] += {"accepted": 1, "pending": 0.5}.get(d, 0)
    return {a: (ok[AGENT_OF.get(a, a)] + 1) / (n[AGENT_OF.get(a, a)] + 2) for a in EFFORT}, last


def plan(policy=None):
    """every target the development half points to, with what it costs today (an upper bound of the gain), what
    is reachable when that can be simulated, the effort of an attempt, and a priority: expected gain per effort"""
    policy = policy or tp.policy_file()
    recs, ind = measure(policy)
    n, u0 = ind["dev"]["n"], utility(ind["dev"])
    dev = [r for r in recs if r["split"] == "dev" and r["cause"]]
    rates, tried = success_rates()
    repos = known_repositories()
    stake = lambda rs: 100 * (sum(not r["right"] for r in rs) + LAMBDA * sum(r["step"] == "llm" for r in rs)) / n
    gain = lambda p: 100 * (utility(measure(p)[1]["dev"]) - u0)
    targets = []

    def add(target, action, rs, reachable=None, note="", **extra):
        up = stake(rs)
        g = up if reachable is None else reachable
        targets.append({"target": target, "action": action, "files": len(rs), "wrong": sum(not r["right"] for r in rs),
                        "llm": sum(r["step"] == "llm" for r in rs), "upper": round(up, 3),
                        "reachable": None if reachable is None else round(reachable, 3), "effort": EFFORT[action],
                        "rate": round(rates[action], 2), "priority": round(max(g, 0) * rates[action] / EFFORT[action], 4), "note": note,
                        **extra})

    # a grammar per language: what a perfect one would bring is simulated
    by_lang = collections.defaultdict(list)
    for r in dev:
        if r["cause"] in ("no grammar", "own errors") and r["label"] != "Text":
            by_lang[r["label"]].append(r)
    for lang, rs in by_lang.items():
        url = next((u for k, u in repos.items() if keys([k]) & keys([lang])), None)
        has = sum(r["cause"] == "own errors" for r in rs) > len(rs) / 2
        past = [d for (a, pr), d in tried.items() if pr.endswith(f"for {lang}")]
        if "accepted" in past:
            continue
        action = "repair" if has else "harvest" if url and not past else "synthesize"
        note = ("a grammar exists and fails on these files" if has else (url or "").replace("https://", "") if action == "harvest"
                else "a repository was tried and rejected" if past else "no grammar known")
        add(lang, action, rs, gain({**policy, "oracle": [lang]}), note, url=url)
    # the mapping, per extension: only an upper bound (the LLM's answers are stored, so a better list of
    # candidates cannot show its effect)
    by_ext = collections.defaultdict(list)
    for r in dev:
        if r["cause"] in ("no candidate", "mapping misses") and r["ext"] and r["label"] != "Text":
            by_ext[r["ext"]].append(r)
    for ext, rs in by_ext.items():
        if len(rs) < 2:
            continue
        labels = [l for l, k in collections.Counter(r["label"] for r in rs).items() if k >= 2]
        labels = [l for l in labels if not any(pr == f"{ext} may be {l}" for (_, pr) in tried)]
        if labels:
            add(ext, "mapping", rs, None, "may be " + ", ".join(labels[:4]) + "; gain not measurable without new LLM answers", labels=labels)
    by_ext = collections.defaultdict(list)
    for r in dev:
        if r["cause"] == "several parse":
            by_ext[r["ext"]].append(r)
    for ext, rs in by_ext.items():
        add(ext or "(no extension)", "query", rs, None, "several candidates parse: a query to tell them apart")
    by_ext = collections.defaultdict(list)
    for r in dev:
        if r["cause"] == "synid kept":
            by_ext[r["ext"] or "(no extension)"].append(r)
    for ext, rs in by_ext.items():
        if len(rs) >= 3:
            add(ext, "synid", rs, None, "Synid's wrong answer is kept; labels: " + ", ".join(sorted({r["label"] for r in rs})[:4]))
    targets.sort(key=lambda t: -t["priority"])
    # areas: what each component could bring at most, all its targets together
    langs = [t["target"] for t in targets if t["action"] in ("harvest", "synthesize", "repair")]
    areas = [("Grammars: a perfect grammar for every language in the queue", gain({**policy, "oracle": langs}), len(langs), "simulated"),
             ("Mapping: extensions it does not know, or lacks the language for", stake([r for r in dev if r["cause"] in ("no candidate", "mapping misses") and r["ext"]]),
              sum(t["action"] == "mapping" for t in targets), "upper bound: needs new LLM answers to measure"),
             ("… of which the extensions where a language comes back at least twice", sum(t["upper"] for t in targets if t["action"] == "mapping"),
              sum(t["action"] == "mapping" for t in targets), "upper bound"),
             ("No file name or extension: only the content can tell", stake([r for r in dev if r["cause"] == "no candidate" and not r["ext"]]), 0,
              "upper bound: the LLM, Synid, context"),
             ("Synid: wrong answers that are kept", stake([r for r in dev if r["cause"] == "synid kept"]),
              sum(t["action"] == "synid" for t in targets), "upper bound"),
             ("Queries: several candidates parse, or a wrong one does", stake([r for r in dev if r["cause"] in ("several parse", "loose parse")]),
              sum(t["action"] == "query" for t in targets), "upper bound"),
             ("LLM step: a perfect LLM on the files sent to it", 100 * sum(r["step"] == "llm" and not r["right"] for r in recs if r["split"] == "dev") / n,
              0, "upper bound")]
    return targets, areas, ind, rates


def cmd_plan():
    targets, areas, ind, rates = plan()
    R = ["# The loop's plan: what to try first\n",
         f"*From the development half ({ind['dev']['n']:,} files), by `bench/loop.py plan`. Gains are in points of utility "
         f"(right − {LAMBDA} × sent to the LLM; today {100 * utility(ind['dev']):.2f}). **Upper bound**: what the target costs today, "
         "its files still wrong plus the LLM calls it causes. **Reachable**: the gain if the target were solved perfectly, when that "
         "can be simulated (a perfect grammar for a language). **Priority**: reachable (else upper bound) × how often that kind of "
         "action has been accepted so far ÷ the effort of one attempt.*\n",
         "## Areas\n", "| area | gain at most | targets | |", "|---|---:|---:|---|"]
    main = sorted((a for a in areas if not a[0].startswith("…")), key=lambda a: -a[1])
    for name, g, k, how in main:
        R.append(f"| {name} | {g:+.2f} | {k or ''} | {how} |")
        if name.startswith("Mapping"):
            for sub in (a for a in areas if a[0].startswith("…")):
                R.append(f"| {sub[0]} | {sub[1]:+.2f} | | {sub[3]} |")
    R += ["\n## Kinds of action\n", "| action | effort of one attempt | accepted so far (smoothed) |", "|---|---:|---:|"]
    what = {"policy": "a setting of the pipeline", "mapping": "an entry of the mapping (an expert checks it)",
            "harvest": "build a grammar from a known repository", "query": "a query that tells candidates apart (no agent yet)",
            "synthesize": "an LLM agent writes a grammar", "repair": "an LLM agent repairs a grammar (no agent yet)",
            "synid": "a change in Synid (reported to its maintainers)"}
    for a, e in EFFORT.items():
        R.append(f"| {a}: {what[a]} | {e} | {100 * rates[a]:.0f} % |")
    low = [t for t in targets if t["effort"] <= 2][:15]
    cols = ("| target | action | files | still wrong | LLM calls | upper bound | reachable | priority | note |\n"
            "|---|---|---:|---:|---:|---:|---:|---:|---|")
    row = lambda t: (f"| {t['target']} | {t['action']} | {t['files']} | {t['wrong']} | {t['llm']} | {t['upper']:.2f} | "
                     f"{'' if t['reachable'] is None else format(t['reachable'], '+.2f')} | {t['priority']:.3f} | {t['note']} |")
    R += ["\n## Low-hanging fruits: an attempt costs little\n", cols] + [row(t) for t in low]
    R += ["\n## Every target, by priority (the first 40)\n", cols] + [row(t) for t in targets[:40]]
    R.append(f"\n{len(targets)} targets in all.")
    (paths.RESULTS / "LOOP_PLAN.md").write_text("\n".join(R) + "\n")
    print("\n".join(R))
    return targets


# ── commands ────────────────────────────────────────────────────────────────────────────────────────
def cmd_auto():
    """the cheapest first: the pipeline's settings, then the plan's targets by priority, within a budget of effort"""
    arg = lambda name, d: type(d)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else d
    budget, max_orders = arg("--budget", 20.0), arg("--orders", 3)
    policy = tp.policy_file()
    recs, before = measure(policy)
    start = before
    log({"agent": "loop", "proposal": "start", "decision": "", "test": show(before["test"]), "dev": {"before": show(before["dev"])},
         "validation": {"before": show(before["validation"])}})
    print("start", {s: show(before[s]) for s in tp.SPLITS}, flush=True)
    _, tried = success_rates()
    for what, p, ind, detail, expert in policy_agent(policy, before):
        if ("policy", what) not in tried:
            ok, _ = judge("policy", what, before, ind, detail, expert)
            if ok:
                policy, before = p, ind
    targets, _, _, _ = plan(policy)
    spent, orders, waiting = 0.0, [], collections.Counter()
    for t in targets:
        if spent + t["effort"] > budget:
            continue
        if t["action"] == "mapping":
            spent += t["effort"]
            for lang in t["labels"]:
                ext = t["target"]
                p = {**policy, "extensions": {**policy["extensions"], ext: policy["extensions"].get(ext, []) + [lang]}}
                _, ind = measure(p)
                ok, _ = judge("mapping", f"{ext} may be {lang}", before, ind, {"development files": t["files"]}, True)
                if ok:
                    policy, before = p, ind
        elif t["action"] == "harvest":
            spent += t["effort"]
            recs, _ = measure(policy)
            policy, before = harvest_agent(policy, before, recs, 1, only=t["target"])
        elif t["action"] == "synthesize" and len(orders) < max_orders:
            orders.append((t["target"], cmd_order(t["target"])))
        else:
            waiting[t["action"]] += 1
        save(policy)
    _, end = measure(policy)
    log({"agent": "loop", "proposal": "end", "decision": "", "test": show(end["test"]), "dev": {"after": show(end["dev"])},
         "validation": {"after": show(end["validation"])}})
    print("end  ", {s: show(end[s]) for s in tp.SPLITS})
    print(f"effort spent: {spent:.0f} of {budget:.0f}; test quarter (reported only):", show(start["test"]), "→", show(end["test"]))
    if orders:
        print("work orders written for a grammar agent:", ", ".join(f"{l} ({d})" for l, d in orders))
    if waiting:
        print("targets left for want of an agent or of budget:", dict(waiting))
    cmd_report()
    cmd_plan()


def cmd_status():
    policy = tp.policy_file()
    recs, ind = measure(policy)
    R = ["# The loop: where things stand\n", f"*Policy: {json.dumps({k: v for k, v in policy.items() if k != 'extensions'})}; "
         f"{sum(len(v) for v in policy['extensions'].values())} additions to the mapping. Utility = right − {LAMBDA} × LLM.*\n",
         "| files | n | right | sent to the LLM | right with no LLM | utility |", "|---|---:|---:|---:|---:|---:|"]
    for s in tp.SPLITS:
        x = ind[s]
        R.append(f"| {s} | {x['n']:,} | {100 * x['right']:.1f} % | {100 * x['llm']:.1f} % | {100 * x['no_llm']:.1f} % | {100 * utility(x):.2f} |")
    A = tp.aggregate(recs, "dev")
    R += ["\n## Queue, from the development half\n", "| cause | files | LLM calls | still wrong |", "|---|---:|---:|---:|"]
    for k, label, _ in sorted(tp.CAUSES, key=lambda c: -A["losses"][c[0]]["n"]):
        x = A["losses"][k]
        if x["n"]:
            R.append(f"| {label} | {x['n']} | {x['llm']} | {x['wrong']} |")
    repos = known_repositories()
    R += ["\n### Languages to give a grammar (missing, or failing on its own files)\n",
          "| language | development files | a repository is known |", "|---|---:|---|"]
    for lang, n in language_queue(recs).most_common(25):
        url = next((u for k, u in repos.items() if keys([k]) & keys([lang])), "")
        R.append(f"| {lang} | {n} | {url.replace('https://', '')} |")
    ex = collections.Counter(r["ext"] for r in recs if r["split"] == "dev" and r["cause"] == "no candidate" and r["ext"])
    R += ["\n### Extensions the mapping does not know\n", ", ".join(f"`{e}` ({n})" for e, n in ex.most_common(30)) + "\n"]
    (OUT / "loop").mkdir(exist_ok=True)
    (OUT / "loop" / "STATUS.md").write_text("\n".join(R) + "\n")
    print("\n".join(R))


def cmd_order(language):
    """what a grammar author needs, and nothing from the validation or test quarters"""
    recs, _ = measure(tp.policy_file())
    D = tp.data()
    slug = re.sub(r"[^a-z0-9]+", "-", language.lower()).strip("-")
    dst = OUT / "loop" / "orders" / slug
    shutil.rmtree(dst, ignore_errors=True)
    (dst / "dev").mkdir(parents=True)
    (dst / "neg").mkdir()
    lk = keys([language])
    own, others = [], []
    for i, c in D["cases"].items():
        if c["split"] != "dev":
            continue
        f = BENCH / "benchmarks" / c["bench"] / "files" / c["sha1_git"]
        if not f.exists() or f.stat().st_size > 200000:
            continue
        (own if lk & keys(a for a in c["accept"].split(";") if a) else others).append((c, f))
    for c, f in own:
        shutil.copy(f, dst / "dev" / (c["sha1_git"][:10] + (os.path.splitext(c["filename"])[1] or "")))
    random.seed(7)
    for c, f in random.sample(others, min(400, len(others))):
        shutil.copy(f, dst / "neg" / c["sha1_git"][:12])
    (dst / "ORDER.md").write_text(
        f"# Work order: a tree-sitter grammar for {language}\n\n"
        f"- `dev/`: {len(own)} files of {language} (development half of the benchmark). Use them freely.\n"
        f"- `neg/`: files in other languages. Use them only to measure false accepts.\n"
        f"- Write `grammar.js` (and `src/` generated by `tree-sitter generate`) in this directory.\n"
        f"- Base the grammar on the language's definition, not only on these files; it must reject what is not {language}.\n"
        f"- \"Parses cleanly\": no ERROR and no MISSING node.\n\n"
        f"Judged by `bench/loop.py try grammar <symbol> {dst} --language \"{language}\" --generate`:\n"
        f"accepted if it raises the pipeline's utility on the development half and on the validation quarter.\n")
    print(dst, f"{len(own)} development files")
    return dst


def cmd_report():
    rows = [json.loads(l) for l in open(LOG)] if LOG.exists() else []
    R = ["# The loop's log\n",
         "*Every proposal the loop has made, accepted or not (`bench/loop.py`). A proposal is made and measured on the "
         "development half; the validation quarter decides; the test quarter is only reported, at the start and at the end of a "
         "run. Gains are in points of utility: share of files labelled rightly minus λ × share of files sent to the LLM.*\n"]
    runs = [r for r in rows if r["agent"] == "loop"]
    if runs:
        R += ["## Runs\n", "| date | | test: right | test: sent to the LLM | test: right with no LLM |", "|---|---|---:|---:|---:|"]
        for r in runs:
            t = r["test"]
            R.append(f"| {r['date']} | {r['proposal']} | {t['right']} % | {t['llm']} % | {t['no_llm']} % |")
    props = list({(r["agent"], r["proposal"]): r for r in rows if r["agent"] != "loop"}.values())  # the last judgement of each
    c = collections.Counter((r["agent"], r["decision"]) for r in props)
    R += ["\n## Proposals\n", "| agent | accepted | pending (no evidence on validation) | rejected |", "|---|---:|---:|---:|"]
    for a in sorted({r["agent"] for r in props}):
        R.append(f"| {a} | {c[(a, 'accepted')]} | {c[(a, 'pending')]} | {c[(a, 'rejected')]} |")
    for dec, title in (("accepted", "Accepted"), ("pending", "Pending: a gain on the development half that the validation quarter cannot confirm"),
                       ("rejected", "Rejected")):
        sel = [r for r in props if r["decision"] == dec]
        if not sel:
            continue
        R += [f"\n### {title}\n", "| agent | proposal | gain: development | validation | note |", "|---|---|---:|---:|---|"]
        for r in sel[:80]:
            g = r.get("gain", {})
            note = "; ".join(f"{k}: {v}" for k, v in (r.get("detail") or {}).items())
            if r.get("needs_expert") and dec != "rejected":
                note = (note + "; " if note else "") + "**needs an expert's approval**"
            if dec == "rejected":
                note = (note + "; " if note else "") + r.get("why", "")
            R.append(f"| {r['agent']} | {r['proposal']} | {g.get('dev', 0):+.2f} | {g.get('validation', 0):+.2f} | {note} |" if g
                     else f"| {r['agent']} | {r['proposal']} | | | {note} |")
        if len(sel) > 80:
            R.append(f"\n… and {len(sel) - 80} more in `loop_log.jsonl`.")
    (paths.RESULTS / "LOOP.md").write_text("\n".join(R) + "\n")
    print(f"results/LOOP.md: {len(props)} proposals")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        cmd_status()
    elif cmd == "plan":
        cmd_plan()
    elif cmd == "auto":
        cmd_auto()
    elif cmd == "order":
        cmd_order(sys.argv[2])
    elif cmd == "report":
        cmd_report()
    elif cmd == "try" and sys.argv[2] == "grammar":
        policy = tp.policy_file()
        _, before = measure(policy)
        language = sys.argv[sys.argv.index("--language") + 1]
        name = sys.argv[3] if "@" in sys.argv[3] else sys.argv[3] + "@loop"
        ok, policy, _ = try_grammar("grammar", name, sys.argv[4], language, policy, before, "--generate" in sys.argv)
        save(policy)
        cmd_report()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
