# The loop's plan: what to try first

*From the development half (5,226 files), by `bench/loop.py plan`. Gains are in points of utility (right − 0.1 × sent to the LLM; today 75.65). **Upper bound**: what the target costs today, its files still wrong plus the LLM calls it causes. **Reachable**: the gain if the target were solved perfectly, when that can be simulated (a perfect grammar for a language). **Priority**: reachable (else upper bound) × how often that kind of action has been accepted so far ÷ the effort of one attempt.*

## Areas

| area | gain at most | targets | |
|---|---:|---:|---|
| Mapping: extensions it does not know, or lacks the language for | +13.83 | 37 | upper bound: needs new LLM answers to measure |
| … of which the extensions where a language comes back at least twice | +1.04 | | upper bound |
| LLM step: a perfect LLM on the files sent to it | +11.92 |  | upper bound |
| No file name or extension: only the content can tell | +4.56 |  | upper bound: the LLM, Synid, context |
| Synid: wrong answers that are kept | +3.77 | 13 | upper bound |
| Grammars: a perfect grammar for every language in the queue | +2.38 | 226 | simulated |
| Queries: several candidates parse, or a wrong one does | +0.24 | 9 | upper bound |

## Kinds of action

| action | effort of one attempt | accepted so far (smoothed) |
|---|---:|---:|
| policy: a setting of the pipeline | 0.2 | 33 % |
| mapping: an entry of the mapping (an expert checks it) | 1 | 6 % |
| harvest: build a grammar from a known repository | 2 | 17 % |
| query: a query that tells candidates apart (no agent yet) | 3 | 50 % |
| synthesize: an LLM agent writes a grammar | 5 | 75 % |
| repair: an LLM agent repairs a grammar (no agent yet) | 5 | 75 % |
| synid: a change in Synid (reported to its maintainers) | 8 | 50 % |

## Low-hanging fruits: an attempt costs little

| target | action | files | still wrong | LLM calls | upper bound | reachable | priority | note |
|---|---|---:|---:|---:|---:|---:|---:|---|
| .peri | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be Peri; gain not measurable without new LLM answers |
| .p5i | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be Perl5i; gain not measurable without new LLM answers |
| .processing-r | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be Processing.R; gain not measurable without new LLM answers |
| .quackery | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be Quackery; gain not measurable without new LLM answers |
| .sapbot | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be SapbotVM; gain not measurable without new LLM answers |
| .sidef | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be Sidef; gain not measurable without new LLM answers |
| .simpol | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be SIMPOL; gain not measurable without new LLM answers |
| .spad | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be SPAD; gain not measurable without new LLM answers |
| .swahili | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be Swahili; gain not measurable without new LLM answers |
| .torque | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be TorqueScript; gain not measurable without new LLM answers |
| .wdte | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be WDTE; gain not measurable without new LLM answers |
| .xbs | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be XBS; gain not measurable without new LLM answers |
| .zoom | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be Zoomscript; gain not measurable without new LLM answers |
| .lidr | mapping | 2 | 2 | 2 | 0.04 |  | 0.003 | may be Literate Idris; gain not measurable without new LLM answers |
| .pluto | mapping | 2 | 2 | 1 | 0.04 |  | 0.002 | may be Pluto; gain not measurable without new LLM answers |

## Every target, by priority (the first 40)

| target | action | files | still wrong | LLM calls | upper bound | reachable | priority | note |
|---|---|---:|---:|---:|---:|---:|---:|---|
| .cbl | synid | 27 | 27 | 0 | 0.52 |  | 0.032 | Synid's wrong answer is kept; labels: CobolScript, Text, XML |
| YAML | repair | 1 | 0 | 1 | 0.00 | +0.11 | 0.016 | a grammar exists and fails on these files |
| SQLPL | synthesize | 3 | 0 | 3 | 0.01 | +0.09 | 0.013 | no grammar known |
| .hb | synid | 11 | 11 | 0 | 0.21 |  | 0.013 | Synid's wrong answer is kept; labels: Handlebars, JSON, SCSS |
| .scm | query | 11 | 3 | 11 | 0.08 |  | 0.013 | several candidates parse: a query to tell them apart |
| MiniYAML | synthesize | 5 | 4 | 5 | 0.09 | +0.09 | 0.013 | no grammar known |
| .sql | synid | 10 | 10 | 0 | 0.19 |  | 0.012 | Synid's wrong answer is kept; labels: Db2, MySQL, Oracle SQL, PLpgSQL |
| Wolfram Language | repair | 4 | 3 | 4 | 0.07 | +0.07 | 0.010 | a grammar exists and fails on these files |
| C | repair | 11 | 0 | 11 | 0.02 | +0.06 | 0.009 | a grammar exists and fails on these files |
| Scheme | repair | 3 | 0 | 3 | 0.01 | +0.06 | 0.009 | a grammar exists and fails on these files |
| .py | synid | 7 | 7 | 0 | 0.13 |  | 0.008 | Synid's wrong answer is kept; labels: Flask, HTTP (hello-world), MicroPython, PyQt4 |
| .alg | synid | 7 | 7 | 0 | 0.13 |  | 0.008 | Synid's wrong answer is kept; labels: ALGOL 60, ALGOL 68, ALGOL W, ALGOL-M |
| PLSQL | synthesize | 8 | 2 | 8 | 0.05 | +0.05 | 0.008 | a repository was tried and rejected |
| PHP | synthesize | 3 | 2 | 1 | 0.04 | +0.05 | 0.008 | no grammar known |
| Visual Basic .NET | synthesize | 1 | 0 | 1 | 0.00 | +0.05 | 0.007 | no grammar known |
| .as | synid | 6 | 6 | 0 | 0.12 |  | 0.007 | Synid's wrong answer is kept; labels: ActionScript |
| Befunge | synthesize | 3 | 2 | 3 | 0.04 | +0.04 | 0.007 | no grammar known |
| Euphoria | synthesize | 3 | 0 | 3 | 0.01 | +0.04 | 0.007 | no grammar known |
| Quartus Simulation IP | synthesize | 2 | 2 | 2 | 0.04 | +0.04 | 0.006 | no grammar known |
| INI | repair | 6 | 1 | 6 | 0.03 | +0.04 | 0.005 | a grammar exists and fails on these files |
| Smalltalk | repair | 19 | 0 | 19 | 0.04 | +0.04 | 0.005 | a grammar exists and fails on these files |
| Gosu | synthesize | 1 | 1 | 0 | 0.02 | +0.03 | 0.005 | no grammar known |
| Prolog | repair | 7 | 0 | 7 | 0.01 | +0.03 | 0.005 | a grammar exists and fails on these files |
| Raku | synthesize | 2 | 1 | 1 | 0.02 | +0.03 | 0.005 | a repository was tried and rejected |
| Shell | repair | 4 | 0 | 4 | 0.01 | +0.03 | 0.005 | a grammar exists and fails on these files |
| Objective-C | repair | 7 | 1 | 7 | 0.03 | +0.03 | 0.005 | a grammar exists and fails on these files |
| .aug | synid | 4 | 4 | 0 | 0.08 |  | 0.005 | Synid's wrong answer is kept; labels: XML |
| M4 | synthesize | 5 | 1 | 5 | 0.03 | +0.03 | 0.004 | no grammar known |
| .ino | query | 3 | 1 | 3 | 0.03 |  | 0.004 | several candidates parse: a query to tell them apart |
| .sql | query | 3 | 1 | 3 | 0.03 |  | 0.004 | several candidates parse: a query to tell them apart |
| Pawn | synthesize | 4 | 1 | 4 | 0.03 | +0.03 | 0.004 | no grammar known |
| SuperCollider | repair | 14 | 0 | 14 | 0.03 | +0.03 | 0.004 | a grammar exists and fails on these files |
| M4Sugar | synthesize | 4 | 1 | 4 | 0.03 | +0.03 | 0.004 | no grammar known |
| XML | repair | 3 | 1 | 3 | 0.03 | +0.03 | 0.004 | a grammar exists and fails on these files |
| Beef | synthesize | 3 | 1 | 3 | 0.03 | +0.03 | 0.004 | no grammar known |
| NCL | synthesize | 13 | 0 | 13 | 0.03 | +0.03 | 0.004 | no grammar known |
| .4gl | synid | 3 | 3 | 0 | 0.06 |  | 0.004 | Synid's wrong answer is kept; labels: 4gl, SheerPower 4GL |
| .asm | synid | 3 | 3 | 0 | 0.06 |  | 0.004 | Synid's wrong answer is kept; labels: Assembler Bootsect, Assembler MASM DOS, Assembler Vax Ultrix |
| .rpgle | synid | 3 | 3 | 0 | 0.06 |  | 0.004 | Synid's wrong answer is kept; labels: REXX, RPG, Text |
| .t | synid | 3 | 3 | 0 | 0.06 |  | 0.004 | Synid's wrong answer is kept; labels: EJS, Lua, Turing |

285 targets in all.
