# Open questions — help wanted

**tl;dr** The largest gains are in the grammars of the most common languages (C, C++, HTML, CSS leave errors on their own files), in a content check for grammars that accept everything, and in a held-out evaluation on real repositories.

**The engine (ts_classifier)**
- Hang protection inside the tool: tree-sitter's progress callback does not fire inside a scanner
  that loops (COBOL). Does WASM (fuel, epochs) stop it? Does it contain the Crystal abort?
- WASM against native against the Python bindings, on these 13,043 files: speed, and do the trees
  agree? (`ts_matrix.py` gives the reference; the first item of the original to-do list.)
- Why do 638 pairs differ in error counts between `survey` and the Python runs? And why was `survey`
  about ten times slower than the Python bindings on bench-m (745 s against 64 s on the same pairs,
  163 parses timing out)? Measured twice on a busy machine, so the cause is open: the load, or the
  way the new command feeds the parser.
- Build grammars from source at a pinned revision in the registry (most publish no WASM release).

**Evidence**
- Lever 2, in progress: disqualify clean parses that carry no structure (Markdown parses an 81 kB
  COBOL file as one code block with 4 kinds of node), from the `kinds` and `max_leaf_bytes` that
  `survey` already reports.
- `require` queries: PHP needs `(php_tag)`. Which construct for each permissive grammar, and for
  the confusable families (C / C++ / Objective-C, Bash / Zsh, SQL dialects, Verilog /
  SystemVerilog)? Queries that tell language versions apart.
- Where is parsing pointless (Markdown, CSV, plain text, properties) — a list to agree on, so the
  tool does not ask.

**Grammars**
- The head: why do C, C++, HTML and CSS leave errors on their own files — preprocessor, templates,
  dialects? Would a relaxed grammar plus queries do better? (the largest gain by volume)
- COBOL: every fork of the usual grammar hangs alike. Repair, or build on the IBM i one?
- Synthesis on harder cases than Golo: fixed-column languages (RPG, COBOL), languages without a
  formal grammar, the Wolfram grammar that parses none of our Wolfram `.m` files, Mercury, MUMPS.
  Protocol used here: write from the language definition, keep half of the files held out, measure
  false accepts on everything else.
- Test the 53 repositories of `grammar_candidates.json`; harvest the other catalogues.

**Validation**
- A held-out evaluation of `check`: verdicts measured on one half, scored on the other; then on a
  sample of real repositories (popular 1K), where a few languages dominate.
- The cascade with Synid and Jev: tree-sitter as a veto adds about two points over "Synid, then
  Jev" at the cost of more LLM calls, and no policy beats Jev alone on accuracy. Is the value in
  accuracy, in cost, or in an explanation one can show?
- The mapping as a shared artefact: who maintains language ↔ extensions ↔ grammars ↔ verdict, and
  where (here, PL-ultimate-llm, Software Heritage)?
