# A self-improving pipeline

**tl;dr** A loop of six steps — measure, diagnose, propose, test, decide, release — in which the
benchmark's indicators are the target, the table of losses by cause says which component to
change, an agent changes one thing, and a held-out part of the benchmark (plus an expert, when
labels are at stake) decides whether the change is kept. The target is cost-effectiveness: as
much accuracy as possible for a given budget of LLM calls. This is a design; one iteration has
been done by hand (the Golo grammar).

## The loop

```mermaid
flowchart TD
    M["1 · MEASURE<br/>run the benchmark<br/>accuracy · LLM calls · coverage · losses by cause"]
    D["2 · DIAGNOSE<br/>rank the causes<br/>by files at stake and by LLM calls they cost"]
    P{"3 · PROPOSE<br/>one change to one component"}
    G["Grammar agent<br/>harvest · repair · synthesize"]
    Q["Query agent<br/>required construct · tell two candidates apart · refine"]
    MP["Mapping agent<br/>sample the archive · LLM · context"]
    S["Synid<br/>a rule, or a report to its maintainers"]
    L["LLM step<br/>candidate sets · confidence threshold · when to skip"]
    T["4 · TEST<br/>re-run the affected files<br/>on the development half"]
    H{"5 · DECIDE<br/>held-out half:<br/>more accuracy or less cost,<br/>and no regression?"}
    R["6 · RELEASE<br/>one commit · one dashboard snapshot<br/>new mapping, registry, thresholds"]
    X["Reject<br/>keep the trace"]
    DEP["DEPLOYMENT<br/>the policy runs on the archive,<br/>with no ground truth"]
    E(["Experts"])

    M --> D --> P
    P -->|"no grammar,<br/>grammar errors"| G
    P -->|"several parse,<br/>loose parse"| Q
    P -->|"unknown extension,<br/>mapping misses"| MP
    P -->|"Synid kept wrong"| S
    P -->|"LLM weak or costly"| L
    G --> T
    Q --> T
    MP --> T
    S --> T
    L --> T
    T --> H
    H -->|"yes"| R
    H -->|"no"| X
    R -->|"next iteration"| M
    X --> D
    R -.-> DEP
    DEP -.->|"audit samples · surprises ·<br/>extensions that become frequent"| M
    E -.->|"approve any change<br/>of labels or mapping"| MP
    E -.->|"judge a sample<br/>when tools disagree"| H
```

## The six steps

**1 · Measure.** Run the benchmark and compute the indicators (below). Everything is produced by
the scripts of `bench/`; `ts_pipeline.py` simulates the whole workflow and attributes each loss.

**2 · Diagnose.** Rank the causes of loss twice: by files still wrong (accuracy to gain) and by
LLM calls spent (cost to save). Today:

<!-- gen:losses -->
| # | cause | files | LLM calls it costs | the LLM rescues | still wrong | who can act |
|---:|---|---:|---:|---:|---:|---|
| 1 | The extension is unknown or absent | 22.4 % | 442 | 218 | 355 | mapping: new extensions; context; heuristics |
| 2 | The true language has no usable grammar | 7.4 % | 178 | 164 | 26 | grammars: harvest, repair or synthesize |
| 3 | The true language's grammar leaves errors on the file | 4.7 % | 119 | 114 | 5 | grammars: dialects, preprocessor, relax |
| 4 | The true language is not among the extension's candidates | 4.4 % | 107 | 51 | 61 | mapping: add the language, or weights |
| 5 | Synid's wrong answer was kept | 3.5 % | 0 | 0 | 90 | Synid; a refuting grammar |
| 6 | Several candidates parse | 0.4 % | 9 | 7 | 2 | queries that tell them apart; nested languages |
<!-- /gen -->

**3 · Propose.** One agent, one component, one change — small enough to be judged alone.

| cause | agent | what it does | example |
|---|---|---|---|
| no grammar | grammar agent | builds a grammar from a known repository; else synthesizes one from the language's definition | Golo: 520 lines from the official grammar; RPGLE: an existing repository |
| grammar errors on its own language | grammar agent | finds what the failing files share (a dialect, a preprocessor), relaxes or patches the grammar | C with macros; COBOL's hangs |
| several candidates parse | query agent | writes the query that tells them apart | C / C++ / Objective-C headers |
| a wrong language parses | query agent | a required construct, a minimum of structure | PHP needs a PHP tag |
| extension unknown | mapping agent | samples the extension in the archive, asks an LLM with context, proposes languages | a pilot study per extension |
| the mapping misses the language, or treats candidates as equal | mapping agent | adds the language; estimates weights by parsing a sample | `.rs`: Rust, rarely RenderScript |
| Synid's wrong answer is kept | Synid | a rule for the extension, or a report: return candidates rather than `Text` | `.fsf` |
| the LLM is weak or costly | LLM step | passes fewer candidates, abstains under a confidence, is skipped where it does not pay | skip it where Synid names the extension's only language |

**4 · Test.** Re-run only what the change touches (one grammar on its files and on a sample of the
others; one extension's files) on the *development half* of the benchmark. Cheap enough to
iterate: a grammar on every file takes minutes.

**5 · Decide.** On the *held-out half*, which the agent never saw:

- accept if accuracy rises at the same number of LLM calls, or the calls fall at the same accuracy;
- reject on any regression: a file that was right and is now wrong, a new hang or crash, more
  false accepts on other languages;
- a change of label or of the mapping changes what "right" means: an expert approves it, on a
  sample;
- when two tools disagree and no label settles it, the sample goes to an expert.

**6 · Release.** One commit per accepted change; one row in the dashboard's evolution table; the
mapping, the registry and the thresholds that deployment uses are regenerated.

## Indicators: accuracy and cost together

<!-- gen:indicators -->
| indicator | today |
|---|---:|
| workflow right | 78.9 % |
| files sent to the LLM | 33.5 % |
| right with no LLM at all | 60.9 % |
| right with an LLM for about 13 % of files | 70.4 % |
| settled by tree-sitter, and right | 6.3 %, 89.4 % |
| files not settled rightly without an LLM | 42.8 % |
<!-- /gen -->

Coverage (languages and extensions with a usable grammar) and robustness (hangs, crashes,
timeouts) are in [results/INVENTORY.md](../results/INVENTORY.md) and
[results/REPORT.md](../results/REPORT.md).

The cost curve is the thing to move, not one number:

<!-- gen:cost -->
| LLM asked for | files sent to the LLM | right | gain per 100 calls |
|---|---:|---:|---:|
| nothing: Synid, the mapping and tree-sitter only | 0 % | 60.9 % | |
| + single-language extension, Synid names another | 1.4 % | 62.0 % | +78 |
| + single-language extension, Synid gives none | 2.9 % | 63.2 % | +77 |
| + ambiguous extension, Synid gives none | 10.5 % | 69.0 % | +76 |
| + ambiguous extension, Synid names a language outside it | 12.6 % | 70.4 % | +69 |
| + no candidate, Synid gives none | 24.5 % | 76.2 % | +48 |
| + no candidate, Synid's language refuted by its grammar | 29.9 % | 78.7 % | +47 |
| + ambiguous extension, Synid's pick refuted by its grammar | 33.5 % | 78.9 % | +5 |
| every file (Jev alone, among candidates) | 100 % | 80.4 % | |
<!-- /gen -->

An improvement is anything that lifts this curve: a grammar that settles files without a call
moves it left; a better mapping moves it up.

**Orders of magnitude for cost.** The LLM is the only step paid per file.
<!-- gen:costnote -->
At Jev's price (about $0.0002 a call), a million files cost $200 with one call each and $1,000 with five. The workflow costs $67 to $335 for 78.9 % right; stopping after the cases that gain most (13 % of files), $25 to $126 for 70.4 %. One call when the LLM chooses among a few candidates, more when it must search a long list.
<!-- /gen -->
Tree-sitter costs compute: 6.5 ms per parse on average here, for a few candidate grammars per file
rather than hundreds; hangs are the risk, not the average. Synid's cost was not measured.

## Guardrails

- **No fitting to the test.** Three parts: the development half for the agents and the verdicts,
  the validation quarter for the decision, the test quarter for the report only. The validation
  quarter is consulted at every proposal, so it wears out: the test quarter is what stays honest.
- **Humans own the ground truth.** Labels and mapping are proposed by agents, approved by experts.
- **One change at a time**, each traceable and reversible.
- **A budget per iteration**: LLM calls, compute, and the number of attempts on one cause before
  it is handed to a human.
- **The benchmark is not the archive.** Periodic samples of deployment (stratified by case and by
  trust level) are labelled and added, so the loop does not optimise for hello-world programs.

## The first version: `bench/loop.py`

<!-- gen:loop -->
The loop proposes on the development half, decides on the validation quarter, and reports on the test quarter. Its target is one number, the utility: the share of files labelled rightly minus 0.1 × the share sent to the LLM (a point of accuracy is worth 10 points of LLM calls; a setting). A change to the pipeline is accepted if the utility rises on both; a grammar, if on the validation quarter it parses at least 70 % of its language's files and at most 2 % of the others, and the utility does not fall. A gain that the validation quarter has no file to confirm is left pending, for an expert.

So far: 109 proposals ([results/LOOP.md](../results/LOOP.md)).

| agent | accepted | pending | rejected |
|---|---:|---:|---:|
| grammar | 2 | 0 | 0 |
| harvest | 0 | 0 | 4 |
| mapping | 1 | 8 | 91 |
| policy | 1 | 0 | 2 |

Accepted: .fsf may be XML; grammar ampl@loop for AMPL; grammar arc@loop for Arc; bases = True (when a language and one that extends it both parse, keep the base).

On the test quarter, from the loop's first start to now: right 78.4 % → 78.9 %, files sent to the LLM 34.36 % → 33.5 %.
<!-- /gen -->

## Prioritising: low-hanging fruits first

Before acting, the loop plans (`bench/loop.py plan`, [results/LOOP_PLAN.md](../results/LOOP_PLAN.md)).
For every target the development half points to — a language without a working grammar, an
extension the mapping does not know, a pair of candidates that both parse, an answer of Synid's
that nothing questions — it estimates:

- **what the target costs today**: its files still wrong, plus the LLM calls it causes — an upper
  bound of the gain;
- **what is reachable**, when that can be simulated: the pipeline is re-run as if the language had
  a perfect grammar;
- **the effort of one attempt**: seconds for a setting or a mapping entry, minutes to build a
  grammar from a repository, a quarter of an hour of an LLM agent to write one, a request to
  another team for Synid;
- **how often that kind of action has been accepted so far** — the loop's memory of what pays.

Priority is expected gain per effort. `auto` then works through the targets in that order within
a budget of effort, and writes work orders for the best grammars to synthesize.

By area, in points of utility on the development half:

<!-- gen:plan -->
| area | gain at most | targets | |
|---|---:|---:|---|
| Mapping: extensions it does not know, or lacks the language for | +13.83 | 37 | upper bound: needs new LLM answers to measure |
| … of which the extensions where a language comes back at least twice | +1.04 | | upper bound |
| LLM step: a perfect LLM on the files sent to it | +11.84 |  | upper bound |
| No file name or extension: only the content can tell | +4.56 |  | upper bound: the LLM, Synid, context |
| Synid: wrong answers that are kept | +3.77 | 13 | upper bound |
| Grammars: a perfect grammar for every language in the queue | +2.40 | 226 | simulated |
| Queries: several candidates parse, or a wrong one does | +0.16 | 6 | upper bound |

The first low-hanging fruits (an attempt costs little):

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
<!-- /gen -->

What this says today:

- **Grammars are not where this benchmark's points are.** A perfect grammar for every one of the
  226 languages in the queue would bring about 2.4 points: the LLM already gets most of those files
  right, and a call saved is worth a tenth of a file gained. Grammars matter for cost, for
  explanation, and for the second objective (parsing the archive) more than for this score.
- **The mapping's stake is large but mostly out of reach here**: most unknown extensions occur
  once in the development half (invented extensions of Rosetta Code and hello-world collections),
  so nothing can be learned for them. Where a language comes back, the stake is about one point,
  and measuring it needs new LLM answers (cents).
- **The largest stakes belong to the LLM step and to Synid**, which this loop does not change yet.
- **The priorities are the benchmark's, and real repositories say otherwise.** On a sample of
  popular-1k ([results/POPULAR1K.md](../results/POPULAR1K.md)), with the current Synid, 85 % of the
  files keep Synid's answer and 7 % would go to the LLM, against 34 % on the benchmark. What weighs
  there: common formats whose grammar accepts anything or does not exist (Markdown, properties,
  TeX), files that their own grammar does not parse (YAML, JSON with comments, SCSS, some C++), and
  extensions the mapping does not know. Synid contradicting the extension is 1 % of the files.
- **The benchmark cannot judge everything, and a trivial test can.** When two candidate languages
  are served by one grammar (Ruby and Mirah, JSON and an OpenAPI document), a parse cannot tell them
  apart, and the tool answered "several parse": invisible on the benchmark, where the loop's rule
  saw no gain, and 19 failures out of 45 on a suite of trivial files
  ([tests/sanity/](../tests/sanity/)). The loop needs evidence of three kinds: labelled files,
  unlabelled real repositories, and files whose answer is beyond doubt.
- **Versions matter.** The benchmark's Synid baseline is two months old, and a first run on the
  sample used a build of June by mistake: 16.5 % of the files had an answer that the extension
  contradicted, 1 % with the current version. Every report now names the version it ran.

## What exists, what is missing

| piece | state |
|---|---|
| benchmark run, indicators, loss attribution, cost curve | exists (`bench/ts_pipeline.py`) |
| development / validation / test split | exists (`ts_analyze.split`) |
| orchestrator: plan by expected gain per effort, acceptance rule, log | exists (`bench/loop.py`) |
| policy agent, mapping agent, harvest agent | exist, automatic |
| grammar agent | half: the loop writes the work order and judges the result; an LLM agent writes the grammar, launched by hand |
| dashboard with snapshots | exists (`ts_dashboard.py --record`) |
| query agent, Synid actions, LLM-step agent | missing |
| fresh LLM answers when the mapping changes (the simulation replays stored ones) | missing |
| deployment samples flowing back into the benchmark | missing |
