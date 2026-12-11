# Limits

**tl;dr** The figures are measured on a benchmark, not on the archive; the mapping's verdicts are in-sample; names are matched by name; one synthesized grammar, for an easy language.

## Thresholds

A grammar's verdict comes from its parses of the benchmark's files (`bench/ts_coverage.py`, `verdict`): **good** — at least 70 % of its language's files parse cleanly and at most 2 % of the other files do; **candidates** — at least 70 %, and more than 2 % of the others; **near** — at least 70 % within 1 % of bytes in ERROR nodes; **weak** — less; **permissive** — at least half of all files parse cleanly; **broken** — it hung or crashed and parses less than half of its language's files; **unmeasured** — fewer than 3 files of its language. "Clean": no ERROR and no MISSING node.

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
