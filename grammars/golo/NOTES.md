# Golo tree-sitter grammar: working notes

## Sources
- Official grammar (authoritative, read in full):
  https://raw.githubusercontent.com/eclipse-archived/golo-lang/master/src/main/jjtree/org/eclipse/golo/compiler/parser/Golo.jjt
  (the repo moved from eclipse/golo-lang to eclipse-archived/golo-lang; version with macros, 2021)
- No other web source was needed. The 32 dev files were used for testing only.

## Design
- No external scanner. Newlines and `#` comments are extras: Golo statements need no
  separator (BlankLine is optional everywhere it appears), so this only over-accepts
  newlines in a few places where Golo forbids them.
- `module` declaration is mandatory, imports must directly follow it (as in Golo.jjt).
  An empty or comment-only file is rejected, as Golo does.
- Single tokens, as in Golo's lexer: class literals (`a.b.C.class`, `.module`), function
  references (`^mod::f\2...`), collection openers (`array[`, `list[`, ...), `.{` of
  multi-imports, strings, `"""` strings, `----` documentation blocks (pure regex).
- Documentation is not an extra: only allowed where Golo.jjt allows it (before module,
  top-level declarations, struct members, union values, augmentation functions).

## Iterations (tree-sitter generate + test)
1. First draft: generate failed, 1 conflict (macro invocation body).
2. Declared the conflict: dev 31/32, neg 0/399.
3. `identifier` made a single visible token (optional leading backtick) so that MISSING
   identifiers are visible nodes; checker fixed to use `has_error`. dev 31/32, neg 0/399.
4. Documentation regex: tree-sitter mis-handles `-{4,}` (closing lines of 5+ dashes failed);
   rewritten as `-----*`. dev 31/32, neg 0/399.
5. `"{0,2}` in the multi-line string regex rewritten as `("|"")?` for the same reason.
   Final: dev 31/32, neg 0/399, own samples (test_samples/) 4/4.

## Conflicts declared
- `[macro_invocation, _toplevel_macro_invocation]`: `&a { &b }` is either a block of
  statements or a block of top-level declarations (Golo uses LOOKAHEAD(4)); dynamic
  precedence prefers the top-level reading. Everything else is resolved by static precedence.

## Dev file that is not valid Golo
- `dev/92ff78b59c.golo` (`module pygments.Example`, the Pygments lexer sample). 3 real
  syntax errors: a stray `}` after `userMatch` (line 46), a missing `)` in `myObj`
  (line 63), and `@another.Module.deco` (line 109; a decorator must be an identifier or
  an invocation). Grammar not bent for it.

## Known deviations from Golo.jjt
More lenient than Golo:
- newlines allowed anywhere between tokens; `a\n(b)` is read as a call and `a\n-1` as a subtraction
- `a < b < c` and `a == b == c` accepted (Golo: one relational/equality operator per level);
  right operand of `* / %` may be a `not` expression
- sign of a number is a separate `-` (so `i -1` is a subtraction, `- 1` a literal)
- keywords are contextual (tree-sitter keyword extraction): `foo: then(1)`, `x: is(y)` parse
- identifier character set approximated with Unicode classes (ASCII part exact)
Stricter / left out:
- `\uXXXX` escapes are only recognised inside string and char literals (Golo pre-processes
  them anywhere in the source)
- string escapes limited to `\n \t \b \r \f \\ \" \'` and `\uXXXX`, as in Golo
- a closing `----` documentation line must end with a newline (as in Golo)
- error-recovery behaviour of the Golo parser (`skipto`) is not modelled

## Files
- `grammar.js`, `tree-sitter.json`, `src/` (generated), `golo.dylib` (built)
- `check.py`: `../../.venv/bin/python check.py dev neg test_samples`
- `test_samples/`: hand-written files covering constructs absent from dev
