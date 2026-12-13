# Tree-sitter as evidence of a file's language

*An experiment on [synid-bench](https://github.com/acherm/synid-bench), for Software Heritage's
syntax identification (Synid). December 2026, exploratory. Feedback and takers for the
[open questions](docs/OPEN_QUESTIONS.md) are welcome.*

Software Heritage archives files in any language. Identifiers (Synid, Linguist, an LLM such as Jev)
name a language from the file name and content, and are sometimes wrong or undecided. A tree-sitter
grammar that parses a file without error is a different kind of evidence. **How strong is it, for
which languages, and where does it help?**

We ran every grammar we could get on the 13,043 labelled files of synid-bench (11 benchmarks, about
1,900 languages) and compared with the stored answers of Synid and Jev.

## Where we stand

| | |
|---|---|
| **Grammars** | **613** measured on every benchmark: 426 from tree-sitter-language-pack, 168 harvested from a catalogue, 15 from other repositories, 4 synthesized here (Golo, Arc, AMPL, and the NPY format of NumPy). |
| **Their verdicts** | 73 good · 57 tell candidates apart · 42 near · 83 weak · 58 accept almost anything · 20 hang or crash · 280 not measurable (too few files) |
| **Languages** | Of GitHub Linguist's 836 languages, **348** have a grammar and **181** have one whose answer means something. |
| **File extensions** | Of the 2,030 extensions of the mapping, **679** have a usable grammar for at least one candidate language (573 for every candidate). They hold about **62 %** of the files with an extension in Software Heritage. |
| **Ambiguous extensions** | 388 extensions have several candidate languages; 184 of them have a usable grammar for some or all candidates. |
| **The workflow** | Mapping, Synid, tree-sitter, then an LLM only on doubt. On a held-out quarter of the benchmark: right on **78.9 %** of files with an LLM call for 34 % of them, and on about 70 % with a call for 13 %. Synid alone: 55.4 %. Jev asked for every file: 80.4 % among the extension's candidates, 73.5 % over 836 languages. |
| **On real repositories** | 40 repositories of Software Heritage's popular-1k (31,000 files), no labels, current Synid (d433099): Synid's answer is kept for 85 % of files (88 % of those also validated by a parse), tree-sitter settles 2 %, 6 % are images or text, and **7 %** would go to the LLM. Synid names a language the extension contradicts for 1 % of files — 16.5 % with a Synid build of June. |
| **The loop** | A first self-improving loop ranks targets by expected gain per effort, proposes changes on half of the benchmark and keeps those a held-out quarter confirms: 4 accepted so far (two synthesized grammars, one mapping entry, one rule). Its plan says where the points are: mostly outside grammars. |

**[Dashboard](docs/dashboard.html)** (one self-contained HTML page: download and open it): every
language and extension, covered, partly covered or missing, ranked by the files at stake.

Details: [results/INVENTORY.md](results/INVENTORY.md) · every language, ranked by files in Software
Heritage: [results/COVERAGE.md](results/COVERAGE.md) · the mapping extension → languages →
grammars → verdict: [results/mapping.json](results/mapping.json).

## What we found

1. **A clean parse alone is not near ground truth.** A file parses cleanly under 65 grammars at the
   median; 58 grammars accept more than half of all files (Markdown, PHP, templates, CSV…). Asking
   for some structure in the tree (at least 5 kinds of nodes) removes 71 % of the wrong parses and
   keeps 94.5 % of the right ones.
2. **As a check on a candidate answer, it is strong.** When Synid names a language and that
   language's strict grammar parses the file cleanly, Synid is right 98.6 % of the time; when the
   grammar leaves errors, 53.7 %.
3. **Among the candidates of an extension, it often decides.** With a verdict per grammar and a
   check of the tree's content, the `check` command decides 31 % of the cases and is right 89.8 % of
   the time; on Synid's answers it says "confirmed" (Synid right 96.8 %), "supported" (87.0 %) or
   "doubt" (49.5 %).
4. **Failure is not conclusive.** Half of the files are in a language without a grammar, and a
   quarter of the others fail their own grammar (C: 52 of 92 files clean).
5. **Grammars hang and crash.** Nearly half of them timed out, hung or crashed at least once; the packaged
   COBOL grammar never returned on 242 files. Scale needs timeouts and isolation.
6. **Existing grammars outside the pack help, unevenly.** RPGLE went from no grammar to 391 of 765
   files parsed cleanly; Mercury and plain MUMPS stay unusable.
7. **A grammar can be synthesized.** A Golo grammar written by an LLM from the language's official
   grammar parses 20 of 21 held-out files and none of the 12,990 files in other languages. Two more
   (Arc, a Lisp that had to be told from other Lisps, and AMPL) were written from work orders of
   the loop and passed its held-out check. A grammar can even recognise a binary format: the NPY
   files of NumPy (53 million in Software Heritage), 990 of 992 real ones, no other file.
9. **Refinement is a query on the tree.** Once a file is known to be Python, one query on its
   imports tags it NumPy, Flask, Django…: 16 of the 24 hello-world programs that the benchmark
   files under a Python framework get their label that way.
8. **By volume, the priority is the head, not the tail.** The grammars that almost work (HTML,
   C++, C, CSS) weigh far more files than the hundreds of languages without any grammar.

Reports: [REPORT.md](results/REPORT.md) (the matrix, cascades with Synid and Jev) ·
[PIPELINE.md](results/PIPELINE.md) (the workflow, its cost, its losses by cause) ·
[CONTENT.md](results/CONTENT.md) (what a clean tree contains) ·
[JEV_ARMS.md](results/JEV_ARMS.md) (does tree-sitter's evidence help the LLM? no) ·
[REFINE.md](results/REFINE.md) (Python and its libraries, by a query) ·
[LEVERS.md](results/LEVERS.md) (a weight per grammar; graded error ratio) ·
[TS_CLASSIFIER.md](results/TS_CLASSIFIER.md) (the `check` command on the benchmark).

## More

| | tl;dr |
|---|---|
| [Grammars](docs/GRAMMARS.md) | Where the 611 grammars come from; the 11 from other repositories, measured one by one; 53 more repositories found and not yet tested. |
| [Changes to ts_classifier](docs/TS_CLASSIFIER.md) | Native grammars in the registry, a `survey` command and a `check` command driven by the mapping. On a private fork, as ts_classifier is not public. |
| [Replay](docs/REPLAY.md) | Every analysis replays in minutes from the packed parses, without any benchmark file. Parsing again needs the files: three benchmarks come with synid-bench, the others are fetched. |
| [Limits](docs/LIMITS.md) | A benchmark, not the archive; what is held out and what is not; names matched by name; few files per language. |
| [Workflow](docs/WORKFLOW.md) | Who decides a file's language, case by case: the extension's candidates, Synid, tree-sitter, an LLM on doubt. What each step is worth, what it costs, and where the losses are. |
| [Self-improving pipeline](docs/SELF_IMPROVEMENT.md) | A loop — measure, diagnose, propose, test, decide, release — in which agents change one component at a time and a held-out part of the benchmark decides. A first version runs (`bench/loop.py`): it plans by expected gain per effort ([results/LOOP_PLAN.md](results/LOOP_PLAN.md)) and logs every proposal ([results/LOOP.md](results/LOOP.md)). |
| [On real repositories](results/POPULAR1K.md) | The workflow on a sample of popular-1k: what each step settles, where Synid and the extension disagree, which grammars fail on real files, what to improve first by volume. |
| [For Synid](docs/FOR_SYNID.md) | What this experiment suggests for Synid itself: distrust an answer the extension does not propose; return candidates rather than `Text`. |
| [Sanity suite](tests/sanity/) | 45 small files whose language is beyond doubt, and three things that must get them right: the grammars (checked on every push), Synid, and ts_classifier's `check`. A non-regression test: it fails when a case that passed starts failing. |
| [Open questions](docs/OPEN_QUESTIONS.md) | The head grammars, a content check for permissive grammars, hang protection, synthesis on harder languages, a held-out evaluation on real repositories. |

## Layout

`bench/` scripts · `tests/sanity/` the non-regression suite · `results/` reports, tables, the mapping, the outcome of every parse in packed
form · `grammars/` the synthesized grammars · `docs/` the pages above and the dashboard. This repository holds no
benchmark file and no ts_classifier code.
