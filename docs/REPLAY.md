# Replay the experiment

**First, the sanity suite** (seconds, no benchmark needed): `python bench/ts_sanity.py grammars` —
45 small files whose language is beyond doubt must parse under their grammar
([tests/sanity/](../tests/sanity/)). With a Synid binary and ts_classifier at hand,
`ts_sanity.py all` also checks that both name the right language; it fails on any regression.

**tl;dr** Three levels: (1) revisit every analysis from the packed parses, with no benchmark file and no parsing — minutes; (2) parse again on the three benchmarks whose files synid-bench stores — minutes; (3) everything — about an hour of parsing plus fetching the files of eight benchmarks. Levels 1 and 2 were checked from a fresh clone of synid-bench.

Three levels, from no data to everything. All need Python 3.12 and a clone of synid-bench
(`git clone https://github.com/acherm/synid-bench`; the figures here are at its commit `14d6b9c`).

```bash
python3 -m venv .venv && .venv/bin/pip install tree-sitter tree-sitter-language-pack==2.1.0
export SYNID_BENCH=/path/to/synid-bench PY=.venv/bin/python   # or paths.local.json, see bench/paths.py
```

### 1. Revisit the analyses — no benchmark file, no parsing (minutes)

`results/parses/` holds the outcome of all 7.9 million parses in a compact form (4.3 MB; what is
kept and what is not: `bench/ts_parses.py`). Checked on a fresh clone of synid-bench without the
contents of eight benchmarks: the reports, the coverage table and the inventory come out identical
(two medians of `CONTENT.md` differ by rounding).

```bash
$PY bench/ts_parses.py unpack             # → out/<bench>/<grammar>.jsonl, out/sizes.json
$PY bench/ts_analyze.py                   # → out/REPORT.md
$PY bench/ts_levers.py                    # → out/LEVERS.md
export PL_ULTIMATE_LLM=/path/to/PL-ultimate-llm   # https://github.com/acherm/PL-ultimate-llm
$PY bench/ts_coverage.py                  # → out/COVERAGE.md, COVERAGE.csv, grammar_stats.json
$PY bench/ts_inventory.py                 # → out/INVENTORY.md
$PY bench/ts_content.py                   # → out/CONTENT.md   (what clean trees contain)
$PY bench/ts_pipeline.py                  # → out/PIPELINE.md  (the workflow, its cost, its losses by cause)
                                          #   --kinds 0, --also permissive, --synid <run>, --jev <run>: policy variants
$PY bench/ts_workflow_doc.py              # writes those figures into docs/WORKFLOW.md and docs/SELF_IMPROVEMENT.md
# on real repositories (needs clones listed in sample/repos.json, a Synid binary, ts_classifier and the registry):
# SYNID=/path/to/synid $PY bench/ts_sample.py synid && $PY bench/ts_sample.py check && $PY bench/ts_sample.py report   # → out/POPULAR1K.md
# $PY bench/ts_refine.py                 # → out/REFINE.md (Python's libraries by a query; needs the benchmark files)
$PY bench/loop.py status                  # the loop: indicators per split, queue of targets (docs/SELF_IMPROVEMENT.md)
$PY bench/loop.py plan                    # … its targets ranked by expected gain per effort → results/LOOP_PLAN.md
# $PY bench/loop.py auto                  # … its automatic agents; needs the benchmark files to build grammars
# paid (about $0.25, an OpenRouter key, and the benchmark files): Jev with tree-sitter's evidence
# $PY bench/ts_jev_arms.py                # → out/JEV_ARMS.md
$PY bench/ts_dashboard.py                 # → out/dashboard.html (--record "note": add a row to its Evolution table)
```

Change a threshold, a name mapping, a decision rule, a cascade: this level is enough.

### 2. Parse again, on the benchmarks whose files synid-bench stores (minutes)

bench-m, bench-fsf and bench-rpgle (1,281 files) are complete after a clone. No compiler is needed:
the pack downloads compiled grammars.

```bash
$PY bench/ts_matrix.py bench-m bench-fsf bench-rpgle   # 426 grammars × 54 files: 2 minutes for bench-m
```

### 3. Everything (about an hour of parsing on 12 cores, plus fetching)

synid-bench does not store the contents of the other eight benchmarks (it stores their cases:
identifier, origin, label). Two ways to get them:

```bash
# from their pinned sources (GitHub repositories, fetched at a fixed commit): seven benchmarks
for b in linguist smola rosetta hello pygments hljs rouge; do
  python3 $SYNID_BENCH/benchmarks/bench-$b/build_cases.py; done
# from Software Heritage, by content identifier: any benchmark — the practical way for bench-cobol,
# whose build_cases.py needs PL-ultimate-llm's study data
export SWH_TOKEN=…                  # anonymous access allows about 120 files an hour; bench-cobol has 605
$PY bench/fetch_files.py bench-cobol
```

Then:

```bash
$PY bench/ts_matrix.py                    # every benchmark, every grammar of the pack
$PY bench/ts_analyze.py && $PY bench/ts_levers.py && $PY bench/ts_coverage.py

# grammars outside the pack (needs the tree-sitter CLI ≥ 0.25 and a C compiler)
$PY bench/ts_extra.py <symbol>@<variant> /path/to/grammar   # → extra/<symbol>@<variant>.dylib
$PY bench/ts_harvest.py                   # go-sitter-forest's catalogue (put its grammars.json in harvest/)
$PY bench/ts_matrix.py g:<symbol>@<variant>                 # parse with these grammars only
$PY bench/ts_tree.py                      # what clean trees contain → out-tree/ (in progress)

# ts_classifier (the fork's branch, see above; needs access) checked out and built in ./ts_classifier
$PY bench/ts_export.py                    # → registry/native/…  and  out/mapping.json
T=ts_classifier/target/release/ts_indexer
$T --registry-path registry --lang native:matlab --lang native:objc survey some.m
$T --registry-path registry check --mapping out/mapping.json some.m
$T --registry-path registry check --mapping out/mapping.json --claim MATLAB some.m
$PY bench/ts_check_eval.py                # → out/TS_CLASSIFIER.md
```

`ts_matrix.py` runs each grammar in its own process and kills it after 6 s on one file; a grammar
that dies 25 times on a benchmark is skipped there. `bench/paths.py` lists the settings.
The scripts that build or load grammars were written for macOS (`.dylib`); elsewhere the library
extension must be adapted in `ts_matrix.py`, `ts_extra.py`, `ts_harvest.py` and `ts_export.py`
(all in `bench/`).
Checked from a fresh clone of synid-bench: level 1 (identical reports) and level 2 on bench-m
(22,969 of 23,004 outcomes identical; the 35 others are parses that hit the 2 s timeout on a busy
machine — timeouts depend on the load). Level 3 was run on one machine only.

**What is not reproducible from public sources.** The third-party grammars are public (table
above; revisions in `results/grammar_candidates.json` and `results/harvest_status.json` where
recorded — the eleven built by hand were taken at their head on 2026-12-11, not pinned). Synid's
and Jev's answers are read from synid-bench's stored runs; Synid's repository is access-restricted,
and so is ts_classifier: everything above runs without it except the last block (`survey`, `check`,
`ts_check_eval.py`).
This repository holds no benchmark file: only case identifiers, counts and reports.
