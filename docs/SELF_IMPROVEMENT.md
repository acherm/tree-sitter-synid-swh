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

| cause | files | LLM calls it costs | still wrong | component |
|---|---:|---:|---:|---|
| extension unknown or absent | 21.9 % | 1,594 | 1,800 | mapping, context, rules |
| no usable grammar for the true language | 8.7 % | 861 | 175 | grammars |
| the mapping misses the true language | 4.5 % | 432 | 215 | mapping |
| Synid's wrong answer is kept | 4.1 % | 0 | 425 | Synid, grammars |
| the grammar leaves errors on its language | 2.2 % | 227 | 13 | grammars |
| several candidates parse; a wrong one parses | 0.4 % | 33 | 11 | queries |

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

| indicator | today | from |
|---|---:|---|
| workflow right | 74.3 % | `results/PIPELINE.md` |
| files sent to the LLM | 30.6 % | |
| right with no LLM at all | 60.5 % | |
| right with an LLM call for at most 15 % of files | 70.2 % | |
| settled by tree-sitter, and right | 5.9 %, 88.6 % | |
| losses by cause | table above | |
| languages with a usable grammar (Linguist's 836) | 179 | `results/INVENTORY.md` |
| grammars that hang, crash or time out | 267 of 606 | `results/REPORT.md` |

The cost curve is the thing to move, not one number:

| LLM asked for | files sent to the LLM | right | gain per 100 calls |
|---|---:|---:|---:|
| nothing | 0 % | 60.5 % | |
| + ambiguous extension and no answer from Synid | 8.4 % | 66.9 % | +76 |
| + ambiguous extension and Synid outside the candidates | 10.3 % | 68.3 % | +76 |
| + single-language extension and no answer, or a clash | 13.4 % | 70.2 % | +58 to +68 |
| + no candidate | 28.9 % | 74.3 % | +26 |
| + Synid's pick refuted by its grammar | 30.6 % | 74.3 % | +3 |
| every file (Jev alone) | 100 % | 73.3 % | |

An improvement is anything that lifts this curve: a grammar that settles files without a call
moves it left; a better mapping moves it up.

**Orders of magnitude for cost.** The LLM is the only step paid per file: at Jev's price, about
$200 per million files with one call each, $1,000 with five (a search over 836 languages). The
workflow asks for 31 % of files and can pass a handful of candidates: $60 to $300 per million.
Tree-sitter costs compute: 6.5 ms per parse on average here, for a few candidate grammars per file
rather than hundreds; hangs are the risk, not the average. Synid's cost was not measured.

## Guardrails

- **No fitting to the test.** Development half for the agent, held-out half for the decision.
  Today the grammars' verdicts are measured in-sample: the split is the first thing to build.
- **Humans own the ground truth.** Labels and mapping are proposed by agents, approved by experts.
- **One change at a time**, each traceable and reversible.
- **A budget per iteration**: LLM calls, compute, and the number of attempts on one cause before
  it is handed to a human.
- **The benchmark is not the archive.** Periodic samples of deployment (stratified by case and by
  trust level) are labelled and added, so the loop does not optimise for hello-world programs.

## What exists, what is missing

| piece | state |
|---|---|
| benchmark run, indicators, loss attribution, cost curve | exists (`bench/`) |
| dashboard with snapshots | exists (`ts_dashboard.py --record`) |
| harvesting grammars from a catalogue; building from a repository | exists (`ts_harvest.py`, `ts_extra.py`) |
| one synthesized grammar, made by this procedure by hand | exists (`grammars/golo/`) |
| development / held-out split for verdicts and thresholds | **missing — first** |
| orchestrator: pick the top cause, launch the agent, apply the acceptance rule | missing |
| mapping agent, query agent, Synid actions | missing |
| deployment samples flowing back into the benchmark | missing |

A first automatic iteration could be narrow: the grammar agent only, on the languages of cause 2,
ranked by files, with the acceptance rule above.
