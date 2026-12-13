#!/usr/bin/env python3
"""A non-regression suite: small files whose language is beyond doubt (tests/sanity/), and three things
that must get them right.

    ts_sanity.py grammars                 each file parses cleanly, with some structure, under its language's
                                          grammar of the pack (needs only the Python packages: runs anywhere)
    ts_sanity.py synid [--record]         Synid ($SYNID) names the expected language
    ts_sanity.py check [--record]         ts_classifier's `check`, with the registry and the mapping, settles on it
    ts_sanity.py all

Exit status 1 when a case fails that the recorded baseline passed (a regression), or, with no baseline,
when any case fails. --record writes the baseline (tests/sanity/baselines/<target>.json): the cases known
to fail today, so that tomorrow's failures are news. Every run writes out/SANITY.md.

Why: a Synid build of June answered GDScript for `export function shared() {…}` in a `.js` file, Python for
an ES module, Assembly for a two-line style sheet. Forty-five files would have said so in a second."""
import csv, json, os, subprocess, sys, tempfile
import paths

DIR = paths.ROOT / "tests" / "sanity"
BASE = DIR / "baselines"


def cases():
    with open(DIR / "cases.csv", newline="") as f:
        return list(csv.DictReader(f))


def name_key(s):
    import re
    return re.sub(r"[^a-z0-9+#*]", "", s.lower())


def ok(case, answer):
    return bool(answer) and name_key(answer) in {name_key(a) for a in case["accept"].split(";")}


def run_grammars():
    import tree_sitter as ts
    import tree_sitter_language_pack as pack
    out = {}
    for c in cases():
        src = (DIR / "files" / c["case_id"] / c["filename"]).read_bytes()
        try:
            lang = pack.get_language(c["grammar"])
        except Exception as e:  # noqa: BLE001
            out[c["case_id"]] = (False, f"grammar {c['grammar']} not available: {type(e).__name__}")
            continue
        root = ts.Parser(lang).parse(src).root_node
        kinds, stack = set(), [root]
        while stack:
            n = stack.pop()
            if n.is_named:
                kinds.add(n.type)
            stack.extend(n.children)
        good = not root.has_error and len(kinds) >= 5
        out[c["case_id"]] = (good, f"{c['grammar']}: " + ("clean" if not root.has_error else "errors") + f", {len(kinds)} kinds")
    return out, f"tree-sitter-language-pack {__import__('importlib.metadata').metadata.version('tree-sitter-language-pack')}"


def run_synid():
    synid = os.environ.get("SYNID") or sys.exit("set $SYNID to a synid binary")
    sys.path.insert(0, str(paths.SYNID_BENCH / "tools"))
    import run  # synid-bench's: writes a configuration from the binary itself, networked strategy off
    with tempfile.TemporaryDirectory() as tmp:
        cfg = os.path.join(tmp, "config.toml")
        os.makedirs(os.path.join(tmp, "out"))
        run.make_config(synid, __import__("pathlib").Path(cfg), __import__("pathlib").Path(tmp) / "out", set())
        p = subprocess.run([synid, "file", "--config", cfg, str(DIR / "files")], capture_output=True, text=True)
    ans, cur = {}, None
    for line in p.stdout.splitlines():
        t = line.strip()
        if t.startswith("[") and cur:
            ans[os.path.basename(os.path.dirname(cur))] = json.loads(t)
            cur = None
        elif t:
            cur = t.rsplit(' "', 1)[0] if t.endswith('"') else t
    out = {}
    for c in cases():
        a = ans.get(c["case_id"])
        out[c["case_id"]] = (bool(a) and len(a) == 1 and ok(c, a[0]), "answers " + (", ".join(a) if a else "nothing"))
    v = subprocess.run(["git", "-C", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(synid)))), "log", "-1",
                        "--format=%h (%cs)"], capture_output=True, text=True).stdout.strip()
    return out, f"Synid {v or 'of unknown version'}, default configuration"


def run_check():
    fs = [str(DIR / "files" / c["case_id"] / c["filename"]) for c in cases()]
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write("\n".join(fs) + "\n")
    p = subprocess.run([str(paths.BIN), "--registry-path", str(paths.WORK / "registry"), "check", "--mapping",
                        str(paths.WORK / "out" / "mapping.json"), "--files-from", f.name], capture_output=True, text=True)
    os.unlink(f.name)
    if p.returncode:
        sys.exit("ts_indexer failed: " + p.stderr[-300:])
    res = {os.path.basename(os.path.dirname(r["file"])): r for r in map(json.loads, p.stdout.splitlines())}
    out = {}
    for c in cases():
        r = res.get(c["case_id"], {})
        got = r.get("language")
        tags = r.get("refinements") or []
        said = (got or r.get("verdict", "no answer")) + (f" [{', '.join(tags)}]" if tags else "")
        out[c["case_id"]] = (r.get("verdict") == "decided" and ok(c, got), "check: " + said)
    return out, "ts_classifier check, with the registry and the mapping of this repository"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    targets = ["grammars", "synid", "check"] if args[:1] == ["all"] else args or ["grammars"]
    cs = {c["case_id"]: c for c in cases()}
    R = ["# Sanity suite\n", f"*{len(cs)} small files whose language is beyond doubt (`tests/sanity/`), by `bench/ts_sanity.py`. "
         "A failure that the recorded baseline did not have is a regression.*\n"]
    status = 0
    for t in targets:
        out, what = {"grammars": run_grammars, "synid": run_synid, "check": run_check}[t]()
        bp = BASE / f"{t}.json"
        known = set(json.loads(bp.read_text())["failing"]) if bp.exists() else None
        failing = sorted(k for k, (good, _) in out.items() if not good)
        regressions = [k for k in failing if known is None or k not in known]
        fixed = sorted(known - set(failing)) if known else []
        if "--record" in sys.argv:
            BASE.mkdir(exist_ok=True)
            bp.write_text(json.dumps({"what": what, "failing": failing}, indent=1) + "\n")
            regressions = []
        status |= bool(regressions)
        R += [f"## {t}: {len(out) - len(failing)} of {len(out)} pass\n", f"{what}.\n"]
        if failing:
            R += ["| case | file | expected | got | |", "|---|---|---|---|---|"]
            for k in failing:
                c = cs[k]
                R.append(f"| {k} | `{c['filename']}` | {c['expected']} | {out[k][1]} | {'**regression**' if k in regressions else 'known'} |")
            R.append("")
        if fixed:
            R.append("Now passing, failing in the baseline: " + ", ".join(fixed) + ".\n")
        print(f"{t}: {len(out) - len(failing)}/{len(out)} pass" + (f"; REGRESSIONS: {', '.join(regressions)}" if regressions else "")
              + (f"; known failures: {len(failing) - len(regressions)}" if failing and not regressions else ""))
    (paths.WORK / "out").mkdir(exist_ok=True)
    (paths.WORK / "out" / "SANITY.md").write_text("\n".join(R) + "\n")
    sys.exit(status)


if __name__ == "__main__":
    main()
