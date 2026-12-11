# Tree-sitter as evidence of a file's language: an experiment on synid-bench

*December 2026. Status: exploratory. Everything here can be rerun; the figures are a snapshot
(`results/`). Feedback, objections and takers for the open questions are welcome.*

## The question

Software Heritage archives files in any language. Identifiers (Synid, Linguist, an LLM such as
Jev) name a language from the file name and content, and are sometimes wrong or undecided. A
tree-sitter grammar that parses a file without error is a different kind of evidence. How strong is
it, for which languages, and where does it help?

We ran every grammar we could get on every file of
[synid-bench](https://github.com/acherm/synid-bench) (11 benchmarks, 13,043 labelled files, about
1,900 languages, with the stored answers of Synid and Jev), and wired the outcome into
ts_classifier, the tree-sitter based file
classifier of the CodeCommons project.

This repository is the experiment: scripts (`bench/`), results (`results/`) and a synthesized
grammar (`grammars/`). It contains neither the benchmark (synid-bench) nor ts_classifier, which is
not public.

## What we found

1. **A clean parse alone is not near ground truth.** A file parses cleanly under 51 grammars at the
   median; 43 grammars accept more than half of all files (Markdown, PHP, templates, CSV…).
   Answering "the one strict grammar that parses" is right 53 % of the time it answers.
2. **As a check on a candidate answer, it is strong.** When Synid names a language and that
   language's grammar is strict and parses the file cleanly, Synid is right 98.6 % of the time; when
   the grammar leaves errors, 53.7 %. With `check --claim` and the mapping: confirmed 96.6 %,
   supported 81.1 %, doubt 39.8 % (in-sample, see Limits).
3. **Among the candidates of an extension, it often decides.** `check` decides 31 % of the
   headline cases with 85.9 % precision (in-sample); 95 % on the `.m` benchmark,
   99.6 % on `.rpgle`.
4. **Failure is not conclusive.** With the pack alone, 43 % of the files are in a language that has
   a grammar (50 % with the grammars added here); a quarter of those fail their own grammar
   (C: 52 of 92 files clean; packaged COBOL: 17 %).
5. **Grammars hang and crash.** The packaged COBOL grammar never returned on 242 files; the
   packaged Crystal grammar aborted the process 107 times; 177 of 438 grammars hit a 2 s timeout,
   hung or crashed at least once. Scale needs timeouts and isolation.
6. **Existing grammars outside the pack help, unevenly.** RPGLE: 0 → 391 of 765 files clean (537
   within 1 % of errors); an IBM i COBOL grammar: 246 of 578 clean, no hang; a maintained Crystal
   grammar: 24 of 29, no crash; Mercury and plain MUMPS: unusable.
7. **A grammar can be synthesized.** A Golo grammar written by an LLM from the language's official
   JavaCC grammar ([`grammars/golo/`](grammars/golo/), 520 lines, 5 iterations) parses 20 of 21 held-out Golo files
   and none of the 12,990 files in other languages.
8. **By volume, the priority is the head, not the tail.** Weighted by Software Heritage's files per
   extension, the "near" grammars (HTML, C++, C, CSS: small errors on their own files) weigh 28 %
   of the files of Linguist's languages; the 405 languages without any grammar, under 5 %.

Reports: [`results/REPORT.md`](results/REPORT.md) (the matrix, the cascades with Synid and Jev),
[`results/LEVERS.md`](results/LEVERS.md) (a weight per grammar; the error ratio as a graded
outcome), [`results/COVERAGE.md`](results/COVERAGE.md) and `COVERAGE.csv` (languages covered and
not, ranked by files in Software Heritage), [`results/TS_CLASSIFIER.md`](results/TS_CLASSIFIER.md)
(ts_classifier against the Python runs and the labels). All are over 438 grammars: the pack's 426, 11
built from other repositories and the synthesized one.

### Grammars from outside the pack

| language | grammar | own files clean | false accepts | incidents |
|---|---|---:|---:|---|
| RPGLE | barrettotte/treesitter-ibmi, `rpgle` | 391 of 765 (+146 within 1 %) | 1.7 % | 3 timeouts |
| RPGLE | same repository, `rpg400` | 761 of 765 | 99.8 % | accepts everything |
| COBOL | same repository, `cobol` | 246 of 578 (+206 within 1 %) | 0.5 % | 6 timeouts |
| COBOL | packaged; yutaro-sakamoto; Seidon1984 | 71–76 of 413 parsed | 0.3 % | 242 hangs each |
| Crystal | crystal-lang-tools | 24 of 29 | 5.1 % | 8 timeouts |
| Crystal | packaged | 8 of 14 parsed | 5.9 % | 107 crashes |
| M / ObjectScript | intersystems/tree-sitter-objectscript | 27 of 37 | 1.2 % | 6 timeouts |
| M | janus-llm/tree-sitter-mumps | 0 of 3 parsed | 1.8 % | times out on half the files |
| Magma | edgarcosta/tree-sitter-magma | 4 of 4 | 0.5 % | — |
| Mercury | NadiaYvette/tree-sitter-mercury | 1 of 25 | 6.1 % | — |
| Golo | synthesized here | 51 of 53 (20 of 21 held out) | 0 % | — |

`results/grammar_candidates.json` lists public grammar repositories for 53 of 70 languages missing
from the pack (unverified quality, many without a licence file), alternatives for weak grammars, and
the catalogues worth harvesting. `results/harvest_status.json`: 171 more grammars were built from
go-sitter-forest's catalogue; their parses were still running when this snapshot was taken.

## Changes to ts_classifier

ts_classifier is not public, and neither are the changes this experiment made to it: they live on
the branch `native-survey-check` of a private fork (`github.com/acherm/ts_classifier`), one commit
on top of ts_classifier's `main` of 2026-10-28 (`c3757f0`). It is a proposal to discuss with the
tool's authors; it has not been formatted or linted. Ask for access.

- **`--lang native:<name>[@<tag>]`**: a registry source for grammars compiled to shared libraries
  (`<registry>/native/<name>/<tag>.<so|dylib|dll>`), since most grammars publish no WASM release.
- **`survey`**: every selected grammar on every file → JSON lines (clean or not, ERROR and MISSING
  nodes, bytes in error, nodes, distinct kinds, largest leaf, time). Reads bytes, takes many files,
  bounds each parse (`--timeout-ms`).
- **`check --mapping <json> [--claim <language>]`**: uses a mapping — extension → candidate
  languages → grammars with a measured verdict — to decide among candidates, or to confirm or
  question a claimed language. A broken grammar is not run; a permissive one only counts with a
  `require` query.

The existing commands are unchanged.

[`results/mapping.json`](results/mapping.json) is the mapping measured here: 2,030 extensions, 335
languages with at least one grammar, each grammar with its verdict (`good`, `candidates`, `near`,
`weak`, `permissive`, `broken`, `unmeasured`) and the counts behind it.

## Replay it

Three levels, from no data to everything. All need Python 3.12 and a clone of synid-bench
(`git clone https://github.com/acherm/synid-bench`; the figures here are at its commit `14d6b9c`).

```bash
python3 -m venv .venv && .venv/bin/pip install tree-sitter tree-sitter-language-pack==2.1.0
export SYNID_BENCH=/path/to/synid-bench PY=.venv/bin/python   # or paths.local.json, see bench/paths.py
```

### 1. Revisit the analyses — no benchmark file, no parsing (minutes)

`results/parses/` holds the outcome of all 5.7 million parses in a compact form (2.7 MB; what is
kept and what is not: `bench/ts_parses.py`). Checked on a fresh clone of synid-bench without the
contents of eight benchmarks: the three reports and the coverage table come out identical.

```bash
$PY bench/ts_parses.py unpack             # → out/<bench>/<grammar>.jsonl, out/sizes.json
$PY bench/ts_analyze.py                   # → out/REPORT.md
$PY bench/ts_levers.py                    # → out/LEVERS.md
export PL_ULTIMATE_LLM=/path/to/PL-ultimate-llm   # https://github.com/acherm/PL-ultimate-llm
$PY bench/ts_coverage.py                  # → out/COVERAGE.md, COVERAGE.csv, grammar_stats.json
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

## Limits

- **In-sample verdicts.** The mapping's verdicts and the thresholds (70 % clean, 2 % false accepts,
  1 % of bytes in error) were set on the files the `check` figures are measured on. The weights of
  `LEVERS.md` are cross-fitted; the `check` figures are not.
- **The benchmark is not the archive.** synid-bench spreads its files over many rare languages
  (hello-world programs, Rosetta Code). Rates per grammar often rest on fewer than 30 files; nothing
  here says how often a file drawn from Software Heritage parses.
- **Names are matched by name.** Grammar ↔ Linguist language is a normalised-name match plus a
  short hand-written list; not audited.
- **Files per extension are not files per language.** The Software Heritage counts are per
  extension, split evenly between the languages that claim it.
- **Rust against Python: 96.6 % identical** on bench-m (18,881 of 19,548 pairs); 588 pairs differ
  in error counts (not investigated), 25 timed out under load, and one batch was not run because
  `make` has two versions in the registry (a mistake of the script, since fixed, not rerun). The
  timings recorded there were taken on a loaded machine and say nothing.
- **Native grammars run in-process**: no protection against a scanner that aborts.
- **One synthesized grammar**, for a small, well-specified language.

## Open questions — help wanted

**The engine (ts_classifier)**
- Hang protection inside the tool: tree-sitter's progress callback does not fire inside a scanner
  that loops (COBOL). Does WASM (fuel, epochs) stop it? Does it contain the Crystal abort?
- WASM against native against the Python bindings, on these 13,043 files: speed, and do the trees
  agree? (`ts_matrix.py` gives the reference; the first item of the original to-do list.)
- Why do 588 pairs differ in error counts between `survey` and the Python runs?
- Build grammars from source at a pinned revision in the registry (most publish no WASM release).

**Evidence**
- Lever 2, in progress: disqualify clean parses that carry no structure (Markdown parses an 81 kB
  COBOL file as one code block with 4 kinds of node), from the `kinds` and `max_leaf_bytes` that
  `survey` already reports.
- `require` queries: PHP needs `(php_tag)`. Which construct for each permissive grammar, and for
  the confusable families (C / C++ / Objective-C, Bash / Zsh, SQL dialects, Verilog /
  SystemVerilog)? Queries that tell language versions apart.
- Where is parsing pointless (Markdown, CSV, plain text, properties) — a list to agree on, so the
  tool does not ask.

**Grammars**
- The head: why do C, C++, HTML and CSS leave errors on their own files — preprocessor, templates,
  dialects? Would a relaxed grammar plus queries do better? (the largest gain by volume)
- COBOL: every fork of the usual grammar hangs alike. Repair, or build on the IBM i one?
- Synthesis on harder cases than Golo: fixed-column languages (RPG, COBOL), languages without a
  formal grammar, the Wolfram grammar that parses none of our Wolfram `.m` files, Mercury, MUMPS.
  Protocol used here: write from the language definition, keep half of the files held out, measure
  false accepts on everything else.
- Test the 53 repositories of `grammar_candidates.json`; harvest the other catalogues.

**Validation**
- A held-out evaluation of `check`: verdicts measured on one half, scored on the other; then on a
  sample of real repositories (popular 1K), where a few languages dominate.
- The cascade with Synid and Jev: tree-sitter as a veto adds about two points over "Synid, then
  Jev" at the cost of more LLM calls, and no policy beats Jev alone on accuracy. Is the value in
  accuracy, in cost, or in an explanation one can show?
- The mapping as a shared artefact: who maintains language ↔ extensions ↔ grammars ↔ verdict, and
  where (here, PL-ultimate-llm, Software Heritage)?
