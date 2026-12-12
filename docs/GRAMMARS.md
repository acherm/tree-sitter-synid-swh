# Grammars: what we have, where they come from

**tl;dr** 613 grammars are measured on every benchmark: the 426 of tree-sitter-language-pack 2.1.0,
168 harvested from go-sitter-forest's catalogue, 15 built from other repositories, 4 synthesized
here. Counts by verdict, language and
extension: [results/INVENTORY.md](../results/INVENTORY.md).

## The pack

`tree-sitter-language-pack` 2.1.0 downloads compiled grammars on demand.
[results/pack_sources.json](../results/pack_sources.json) records the repository, revision and
licence of each of its 426 grammars. Several are not the usual upstream: its Python, Java,
JavaScript, CSS and Rust grammars come from `grammar-orchard` forks.

## Grammars from outside the pack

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

The eleven built by hand were taken at their head on 2026-12-11 and are not pinned.

## Harvested from a catalogue

go-sitter-forest's `grammars.json` lists 516 grammars with pinned revisions; 152 are not in the pack
by name. `bench/ts_harvest.py` fetched each at its revision and built those with a committed
parser: 171 grammars ([results/harvested_grammars.txt](../results/harvested_grammars.txt); 12
repositories could not be fetched, 12 have no committed parser — a `grammar.js` is never executed
here). 168 are measured on every benchmark; three (animationtxt, context, pdxinfo) loop on some
files in a way the per-file alarm does not stop, and are left out. Most harvested grammars are for
configuration formats and niche languages: they add 28 of Linguist's languages, and move the
benchmark's indicators very little.

## Synthesized

Four grammars written by an LLM from the language's or the format's definition, each judged on
files its author never saw.

| language | grammar | its language's files parsed | other files parsed | note |
|---|---|---:|---:|---|
| Golo | [grammars/golo/](../grammars/golo/), 520 lines | 51 of 53 (20 of 21 held out) | 0 of 12,990 | from the official JavaCC grammar; done by hand, before the loop |
| Arc | [grammars/arc/](../grammars/arc/), 424 lines | 20 of 23 (5 of 5 on validation) | 2 of 13,020 | a Lisp: a file must contain an Arc-specific construct, and forms of other Lisps are refused |
| NPY (NumPy's array files) | [grammars/npy/](../grammars/npy/), 40 lines and a small scanner | 990 of 992 real `.npy` files | 0 of 13,043 | a binary format: magic string, version and data read by the scanner, the header (a Python dictionary) by the grammar; the two refused files are not NPY |
| AMPL | [grammars/ampl/](../grammars/ampl/), 893 lines | 18 of 20 (3 of 3 on validation) | 38 of 13,023 | AMPL and GNU MathProg; second version, after a first one was sent back |

Arc and AMPL came from work orders of the loop ([SELF_IMPROVEMENT.md](SELF_IMPROVEMENT.md)): the
agent gets the development half's files of the language and a sample of other files, never the
rest. The two files labelled AMPL that the grammar refuses are not AMPL (a Dynare model and another
`.mod` dialect): their labels were given by a tool, and the grammar is right about them.

Four grammars fetched by the loop from known repositories (PL/SQL, ANTLR, VBA, Raku) were rejected:
each parses about half or less of its language's development files.

The benchmark has no NPY file: that grammar is measured on the `.npy` files of one workstation
([results/external_measures.json](../results/external_measures.json)), and on the benchmark for
false accepts only.
