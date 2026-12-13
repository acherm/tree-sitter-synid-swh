# Notes for Synid

**tl;dr** Two cheap changes on Synid's side would help the workflow most: flag (or drop) an answer
that the file's extension does not propose, and return the candidate languages instead of `Text`
when undecided.

*Unless said otherwise, measured on synid-bench's 10,278 headline cases with Synid 48c3c45 (October
2026, the benchmark's baseline: two months old, so sections 2 to 4 may be out of date), default configuration
(`bench/ts_pipeline.py`, [results/PIPELINE.md](../results/PIPELINE.md)); counted on all of them, and the
benchmark's mix is not the archive's.*

## 1. An answer outside the extension's candidates is almost always wrong

The mapping extension ↔ languages (PL-ultimate-llm's) gives, for a file name, the languages its
extension may be. When Synid names a language that is *not* among them:

| the extension proposes | files | Synid right |
|---|---:|---:|
| one language, Synid names another | 169 | 16 % |
| several languages, Synid names one outside | 509 | 9 % |

Against 95 % and 85 % when Synid's answer is among the candidates. The clash costs nothing to
detect. Examples: `.fsf` files answered ALGOL 68 or reStructuredText; hello-world programs with a
misleading extension.

The exception is real but rare: 14 of these 678 files, where a strict grammar parses the file as
the language Synid named, and Synid is right on all 14.

**Suggestion.** Expose the clash (a flag, or a lower score), or let the extension's candidates
bound the classifier's answer.

On real repositories the picture depends on the version. In a sample of 40 repositories of
popular-1k (31,000 files, [results/POPULAR1K.md](../results/POPULAR1K.md)), Synid names a language
that the extension does not propose for:

| Synid | files with such an answer | examples |
|---|---:|---|
| 9bc1c32 (June 2026) | 16.5 % | `.js` answered GDScript (765 files) or Python (488), `.css` Assembly, `.html` XML, `.json` Carbon |
| d433099 (11 December 2026) | 1.0 % | `.php` answered Blade (130), `.csproj` MSBuild (64), `.mdx` Markdown (25), `.html` Lasso (18) |

So the large misfires are fixed in the current version, and most of what remains is a matter of
naming (MSBuild is XML, Blade templates are PHP files) rather than of error. The benchmark's own
baseline (48c3c45, October) sits between the two: it answers `Text` on small files of that kind.
A suite of 45 trivial files ([tests/sanity/](../tests/sanity/)) tells the three versions apart in a
second: 31, then fewer `Text`-free answers, then 45 of 45.

## 2. `Text` hides Synid's doubt

Synid returns several languages for 0.2 % of the files; when undecided it mostly answers `Text`
(2,629 of the benchmark's 13,043 files in the default configuration). A set of candidates is
something the next steps can narrow — tree-sitter by parsing, an LLM by choosing among few options;
`Text` is not.

With the Pygments step off (synid-bench's `no-pygmentsheuristics` run), Synid alone goes from
55.4 % to 61.7 %, and the workflow needs an LLM for 15 % of the files instead of 34 %, for 70.9 %
right instead of 78.8 %: fewer calls, because Synid commits more often, and less accuracy, because
some of those commitments are wrong and nothing questions them.

**Suggestion.** Return the candidates (with scores) instead of `Text`; keep `Text` for files that
are text.

## 3. Wrong answers that nothing questions

370 files (3.6 %) keep a wrong answer of Synid's through the whole workflow: the extension agrees
with it and no grammar refutes it. They are the hardest losses to remove from outside Synid. Many
are refinements rather than errors (Android answered Java, XSLT answered XML).

## 4. What would help from Synid's output

- **Which strategy answered** (file name, extension, shebang, heuristic, classifier) and **a
  score**: accuracy per strategy and score is cheap to measure on the benchmark and would say when
  an answer needs a second opinion.
- **A stable name per language**, aligned with Linguist's: answers are matched by name here.
