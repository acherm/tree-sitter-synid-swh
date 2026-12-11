#!/usr/bin/env python3
"""Parse every case of a synid-bench benchmark with every tree-sitter grammar.

    ts_matrix.py bench-m [bench-linguist …]      (no argument: every benchmark)

Output: out/<bench>/<grammar>.jsonl, one row per case:
    [case_id, status, n_error, n_missing, error_bytes, n_nodes, ms]
status: ok       the tree has no ERROR and no MISSING node
        err      it has some
        timeout  tree-sitter gave up after SOFT_S (its own cancellation)
        hang     the process had to be killed after HARD_S (a scanner that never returns)
        crash    the process died (an assertion or a segfault in the grammar's scanner)
        empty    0-byte file
        skipped  the grammar had already hung or crashed MAX_DEATHS times on this benchmark

A grammar runs in a child process (`--child`), which writes a row as soon as a case is
parsed. When the child dies, the parent blames the case after the last row and restarts
the child on the next one.
"""
import csv, json, os, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

import paths

BENCH_ROOT = str(paths.SYNID_BENCH / "benchmarks")
HERE = str(paths.WORK)  # parses, built grammars
OUT = os.path.join(HERE, "out")
EXTRA = os.path.join(HERE, "extra")
SOFT_S, HARD_S, MAX_DEATHS = 2.0, 6, 25


def cases(bench):
    with open(os.path.join(BENCH_ROOT, bench, "cases.csv"), newline="") as f:
        f.readline()  # "# bench/version — …"
        return [(r["case_id"], r["sha1_git"]) for r in csv.DictReader(f)]


def extras():
    """grammars outside the pack: extra/<name>.dylib, built by ts_extra.py"""
    return sorted(f[:-6] for f in os.listdir(EXTRA) if f.endswith(".dylib")) if os.path.isdir(EXTRA) else []


def load(grammar):
    import tree_sitter as ts
    lib = os.path.join(EXTRA, grammar + ".dylib")
    if os.path.exists(lib):
        import ctypes
        fn = getattr(ctypes.CDLL(lib), "tree_sitter_" + grammar.split("@")[0])
        fn.restype = ctypes.c_void_p
        return ts.Language(fn())
    import tree_sitter_language_pack as pack
    return pack.get_language(grammar)


def child(bench, grammar, start, dst):
    import tree_sitter as ts
    import tree_sitter_language_pack as pack

    lang = load(grammar)
    parser = ts.Parser(lang)
    q_err = ts.Query(lang, "(ERROR) @e")
    try:
        q_mis = ts.Query(lang, "(MISSING) @m")
    except Exception:
        q_mis = None
    signal.signal(signal.SIGALRM, signal.SIG_DFL)  # the alarm kills, whatever C code is running
    with open(dst, "a") as out:
        for case_id, sha in cases(bench)[start:]:
            with open(os.path.join(BENCH_ROOT, bench, "files", sha), "rb") as f:
                src = f.read()
            if not src:
                row = [case_id, "empty", 0, 0, 0, 0, 0]
            else:
                signal.alarm(HARD_S)
                t0 = time.perf_counter()
                deadline = t0 + SOFT_S
                parser.reset()
                try:
                    tree = parser.parse(lambda off, _pt: src[off:off + 65536],
                                        progress_callback=lambda *_: time.perf_counter() > deadline)
                except ValueError:  # "Parsing failed": cancelled by the progress callback
                    tree = None
                ms = round((time.perf_counter() - t0) * 1000, 2)
                if tree is None:
                    row = [case_id, "timeout", 0, 0, 0, 0, ms]
                else:
                    root = tree.root_node
                    n_err = n_mis = err_bytes = 0
                    if root.has_error:
                        spans = sorted((n.start_byte, n.end_byte)
                                       for n in ts.QueryCursor(q_err).captures(root).get("e", []))
                        n_err, end = len(spans), 0
                        for a, b in spans:  # union of the ERROR spans (they nest)
                            a = max(a, end)
                            if b > a:
                                err_bytes += b - a
                                end = b
                        if q_mis is not None:
                            n_mis = len(ts.QueryCursor(q_mis).captures(root).get("m", []))
                    row = [case_id, "err" if root.has_error else "ok", n_err, n_mis, err_bytes,
                           root.descendant_count, ms]
                signal.alarm(0)
            out.write(json.dumps(row) + "\n")
            out.flush()


def supervise(bench, grammar):
    dst = os.path.join(OUT, bench, grammar + ".jsonl")
    if os.path.exists(dst):
        return bench, grammar, 0, None
    part = dst + ".part"
    if os.path.exists(part):
        os.remove(part)
    ids = [c for c, _ in cases(bench)]
    deaths, last_err = 0, None
    while True:
        done = sum(1 for _ in open(part)) if os.path.exists(part) else 0
        if done >= len(ids):
            break
        if deaths >= MAX_DEATHS:
            with open(part, "a") as f:
                for c in ids[done:]:
                    f.write(json.dumps([c, "skipped", 0, 0, 0, 0, 0]) + "\n")
            break
        p = subprocess.run([sys.executable, os.path.abspath(__file__), "--child", bench, grammar,
                            str(done), part], capture_output=True, text=True)
        if p.returncode == 0:
            continue
        now = sum(1 for _ in open(part)) if os.path.exists(part) else 0
        if now >= len(ids):
            break
        if p.returncode > 0 and now == done and "Traceback" in p.stderr:
            # a Python error before any parse: the grammar cannot be loaded or queried
            return bench, grammar, 0, p.stderr.strip().splitlines()[-1][:300]
        deaths += 1
        last_err = (p.stderr.strip().splitlines() or [""])[-1][:300]
        status = "hang" if p.returncode == -signal.SIGALRM else "crash"
        with open(part, "a") as f:
            f.write(json.dumps([ids[now], status, 0, 0, 0, 0, 0]) + "\n")
    os.replace(part, dst)
    return bench, grammar, deaths, last_err


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        return child(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5])
    import tree_sitter_language_pack as pack
    only = [a[2:] for a in sys.argv[1:] if a.startswith("g:")]  # g:<grammar>: only these grammars
    benches = [a for a in sys.argv[1:] if not a.startswith("g:")] or sorted(os.listdir(BENCH_ROOT))
    for b in benches:
        os.makedirs(os.path.join(OUT, b), exist_ok=True)
    tasks = [(b, g) for b in benches for g in (only or pack.manifest_languages() + extras())]
    t0, n, notes = time.time(), 0, []
    with ThreadPoolExecutor(max_workers=max(1, (os.cpu_count() or 4) - 2)) as ex:
        for b, g, deaths, err in ex.map(lambda t: supervise(*t), tasks):
            n += 1
            if deaths or err:
                notes.append({"bench": b, "grammar": g, "deaths": deaths, "last_error": err})
                print(f"  {b} {g}: {deaths} hang/crash; {err}", flush=True)
            if n % 100 == 0:
                print(f"{n}/{len(tasks)} {time.time() - t0:.0f}s", flush=True)
    with open(os.path.join(OUT, f"notes-{int(t0)}.json"), "w") as f:
        json.dump(notes, f, indent=1)
    print(f"finished in {time.time() - t0:.0f}s; {len(notes)} grammar runs with incidents")


if __name__ == "__main__":
    main()
