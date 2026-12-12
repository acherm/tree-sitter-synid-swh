# Limits

**tl;dr** The figures are measured on a benchmark, not on the archive; the workflow is reported on a held-out quarter, the descriptive reports on all files; names are matched by name; one synthesized grammar, for an easy language.

## Thresholds

A grammar's verdict comes from its parses of the benchmark's files (`bench/ts_coverage.py`, `verdict`): **good** — at least 70 % of its language's files parse cleanly and at most 2 % of the other files do; **candidates** — at least 70 %, and more than 2 % of the others; **near** — at least 70 % within 1 % of bytes in ERROR nodes; **weak** — less; **permissive** — at least half of all files parse cleanly; **broken** — it hung or crashed and parses less than half of its language's files; **unmeasured** — fewer than 3 files of its language. "Clean": no ERROR and no MISSING node.

## Limits

- **What is held out, and what is not.** The files are split three ways by a hash of their
  identifier: the grammars' verdicts are measured on the development half, the loop accepts changes
  on the validation quarter, and the workflow's figures ([results/PIPELINE.md](../results/PIPELINE.md))
  are reported on the test quarter, which decides nothing. The thresholds themselves (70 % clean,
  2 % false accepts, 1 % of bytes in error, 5 kinds of nodes) were chosen while looking at all the
  files, before the split existed; and the reports that describe grammars and coverage
  (`REPORT.md`, `COVERAGE.md`, `INVENTORY.md`, the dashboard, `mapping.json`) use all the files, as
  a description should. In-sample and held-out figures of the workflow differ by half a point.
- **A first look at real repositories** ([results/POPULAR1K.md](../results/POPULAR1K.md)): 40
  repositories of popular-1k, without labels. It shows how the files fall into the workflow's cases
  and what each step would settle, not who is right; it is 40 repositories, those over 150 MB left
  out, read at their head and not from the archive.
- **The benchmark is not the archive.** synid-bench spreads its files over many rare languages
  (hello-world programs, Rosetta Code). Rates per grammar often rest on fewer than 30 files; nothing
  here says how often a file drawn from Software Heritage parses.
- **Names are matched by name.** Grammar ↔ Linguist language is a normalised-name match plus a
  short hand-written list; not audited.
- **Files per extension are not files per language.** The Software Heritage counts are per
  extension, split evenly between the languages that claim it.
- **Rust against Python: 96.9 % identical** on bench-m (20,985 of 21,654 pairs); 668 pairs differ
  in error counts (not investigated), one in status. Parse times are close on a quiet machine
  (133 s against 113 s); an earlier tenfold gap was the machine's load.
- **Native grammars run in-process**: no protection against a scanner that aborts.
- **One synthesized grammar**, for a small, well-specified language.
