# Changes to ts_classifier

**tl;dr** Three additions on a private fork: native grammars in the registry, a `survey` command (measure every grammar on every file) and a `check` command (confirm or question a language with the mapping). Validation: [results/TS_CLASSIFIER.md](../results/TS_CLASSIFIER.md).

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
  `require` query; a clean parse counts only if its tree has some structure (`min_kinds`, 5 in the
  mapping exported here); a claim that the extension does not propose is reported as a *clash*,
  and the extension's languages are then tested too; errors under a weak grammar still question a
  claim.

The existing commands are unchanged.

[`results/mapping.json`](../results/mapping.json) is the mapping measured here: 2,030 extensions, 335
languages with at least one grammar, each grammar with its verdict (`good`, `candidates`, `near`,
`weak`, `permissive`, `broken`, `unmeasured`) and the counts behind it.

## Known shortcomings of `check`

- Two candidate languages served by the same grammar (JSON and an OpenAPI document, both parsed by
  `json`) both "parse", and `check` answers "several parse" where it should group them.
- Native grammars run in-process: a scanner that aborts ends the batch.
- The thresholds (1 % of bytes in error for "near", 5 kinds of nodes) are global, not tuned per grammar.
