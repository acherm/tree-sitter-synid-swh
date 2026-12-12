# The loop's log

*Every proposal the loop has made, accepted or not (`bench/loop.py`). A proposal is made and measured on the development half; the validation quarter decides; the test quarter is only reported, at the start and at the end of a run. Gains are in points of utility: share of files labelled rightly minus λ × share of files sent to the LLM.*

## Runs

| date | | test: right | test: sent to the LLM | test: right with no LLM |
|---|---|---:|---:|---:|
| 2026-12-12 | start | 78.4 % | 34.36 % | 60.04 % |
| 2026-12-12 | end | 78.9 % | 33.86 % | 60.55 % |
| 2026-12-12 | start | 78.9 % | 33.5 % | 60.9 % |
| 2026-12-12 | end | 78.9 % | 33.5 % | 60.9 % |

## Proposals

| agent | accepted | pending (no evidence on validation) | rejected |
|---|---:|---:|---:|
| grammar | 2 | 0 | 0 |
| harvest | 0 | 0 | 4 |
| mapping | 1 | 8 | 91 |
| policy | 1 | 0 | 1 |

### Accepted

| agent | proposal | gain: development | validation | note |
|---|---|---:|---:|---|
| mapping | .fsf may be XML | +0.44 | +0.13 | development files: 22; **needs an expert's approval** |
| grammar | grammar ampl@loop for AMPL | +0.02 | +0.01 | development: 12 of 12 of its files, 0.32 % of the others; validation: 3 of 3 of its files, 0.32 % of the others; tool-given labels it disagrees with (to check): bench-smola: RBC04.mod, bench-smola: ex22.mod |
| grammar | grammar arc@loop for Arc | +0.00 | +0.00 | development: 9 of 10 of its files, 0.02 % of the others; validation: 5 of 5 of its files, 0.03 % of the others |
| policy | bases = True (when a language and one that extends it both parse, keep the base) | +0.08 | +0.02 | source: results/bases.json, written by hand |

### Pending: a gain on the development half that the validation quarter cannot confirm

| agent | proposal | gain: development | validation | note |
|---|---|---:|---:|---|
| mapping | .sed may be YAML | +0.08 | +0.00 | development files: 4; **needs an expert's approval** |
| mapping | .fsf may be JSON | +0.04 | +0.00 | development files: 2; **needs an expert's approval** |
| mapping | .erb may be NetLinx+ERB | +0.04 | +0.00 | development files: 2; **needs an expert's approval** |
| mapping | .cfg may be Nim | +0.04 | +0.00 | development files: 2; **needs an expert's approval** |
| mapping | .clipper may be xBase | +0.03 | +0.00 | development files: 2; **needs an expert's approval** |
| mapping | .mad may be MAD | +0.03 | +0.00 | development files: 2; **needs an expert's approval** |
| mapping | .minil may be MINIL | +0.03 | +0.00 | development files: 2; **needs an expert's approval** |
| mapping | .php may be HTML | +0.03 | +0.00 | development files: 4; **needs an expert's approval** |

### Rejected

| agent | proposal | gain: development | validation | note |
|---|---|---:|---:|---|
| policy | strict = ['good', 'candidates'] | +0.13 | -0.03 | gain on the development half, loss on the validation quarter |
| mapping | .pro may be Visual Prolog | +0.00 | +0.00 | development files: 4; no gain on the development half |
| mapping | .clips may be CLIPS | +0.00 | +0.00 | development files: 3; no gain on the development half |
| mapping | .txt may be TI Program | +0.01 | +0.00 | development files: 3; no gain on the development half |
| mapping | .ec may be Rocq Prover | +0.00 | +0.00 | development files: 3; no gain on the development half |
| mapping | .ec may be C | +0.00 | +0.00 | development files: 3; no gain on the development half |
| mapping | .algae may be Algae | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .axe may be Axe | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .cduce may be Cduce | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .clio may be Clio | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .gecho may be Gecho | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .night may be Night | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .qi may be Qi | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .retro may be Retro | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .whenever may be Whenever | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .g may be ANTLR | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .pl may be cplint | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .360 may be 360 Assembly | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .adina may be Adina | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .aime may be Aime | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .basic may be Aquarius BASIC | +0.01 | +0.04 | development files: 2; no gain on the development half |
| mapping | .asic may be ASIC | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .avail may be Avail | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .axiom may be Axiom | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .brace may be Brace | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .brat may be Brat | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .blq may be Burlesque | +0.02 | +0.00 | development files: 2; no gain on the development half |
| mapping | .basic may be Casio BASIC | +0.01 | +0.04 | development files: 2; no gain on the development half |
| mapping | .basic may be CBASIC | +0.01 | +0.04 | development files: 2; no gain on the development half |
| mapping | .cognate may be Cognate | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .cf may be ContextFree | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .basic may be Creative Basic | +0.01 | +0.04 | development files: 2; no gain on the development half |
| mapping | .cube may be Cubescript | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .dao may be Dao | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .dibol-11 may be DIBOL-11 | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .dragonstone may be Dragonstone | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .duckdb may be DuckDB | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .dup may be DUP | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .ecstasy may be Ecstasy | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .ed may be Ed | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .ela may be Ela | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .es may be Es | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .evaldraw may be Evaldraw | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .basic may be Extended Color BASIC | +0.01 | +0.04 | development files: 2; no gain on the development half |
| mapping | .fhidwfe may be Fhidwfe | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .basic may be FUZE BASIC | +0.01 | +0.04 | development files: 2; no gain on the development half |
| mapping | .gastona may be Gastona | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .george may be GEORGE | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .grain may be Grain | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .basic may be GW-BASIC | +0.01 | +0.04 | development files: 2; no gain on the development half |
| mapping | .idl may be IDL | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .imp77 may be Imp77 | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .james may be JAMES II/Rule-based Cellular Automata | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .javafx may be JavaFX Script | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .jovial may be JOVIAL | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .jsish may be Jsish | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .kabap may be Kabap | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .kite may be Kite | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .konsol may be KonsolScript | +0.02 | +0.00 | development files: 2; no gain on the development half |
| mapping | .latitude may be Latitude | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .lhogho may be Lhogho | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .basic may be Liberty BASIC | +0.01 | +0.04 | development files: 2; no gain on the development half |
| mapping | .lily may be Lily | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .little may be Little | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .llvm may be LLVM | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .lse may be LSE | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .lse64 may be LSE64 | -0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .luna may be Luna | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .malbolge may be Malbolge | +0.02 | +0.00 | development files: 2; no gain on the development half |
| mapping | .manool may be MANOOL | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .math may be Wolfram Language | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .basic may be Microsoft Small Basic | +0.01 | +0.04 | development files: 2; no gain on the development half |
| mapping | .min may be Min | +0.02 | +0.00 | development files: 2; no gain on the development half |
| harvest | grammar plsql@loop for PLSQL | -0.04 | +0.00 | verdict on the development half: weak; its language's development files parsed: 8 of 16; other development files parsed: 0.39 %; no gain on the development half |
| harvest | grammar antlr4@loop for ANTLR | +0.01 | +0.02 | verdict on the development half: weak; its language's development files parsed: 4 of 11; other development files parsed: 0.00 %; no gain on the development half |
| harvest | grammar vba@loop for Visual Basic 6.0 | -0.02 | +0.00 | verdict on the development half: weak; its language's development files parsed: 0 of 7; other development files parsed: 0.17 %; no gain on the development half |
| mapping | .minizinc may be MiniZinc | +0.00 | +0.00 | development files: 2; no gain on the development half |
| mapping | .basic may be MSX Basic | +0.01 | +0.04 | development files: 70; no gain on the development half |
| mapping | .basic may be Palo Alto Tiny BASIC | +0.01 | +0.04 | development files: 70; no gain on the development half |
| mapping | .basic may be QL SuperBASIC | +0.01 | +0.04 | development files: 70; no gain on the development half |

… and 16 more in `loop_log.jsonl`.
