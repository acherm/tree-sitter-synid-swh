# tree-sitter-arc — working notes

## Sources
- Arc tutorial: http://www.arclanguage.org/tut.txt (downloaded; all 117 `arc>` expressions
  were extracted and parsed: 0 syntax failures).
- https://arclanguage.github.io/ref/ (index only) and prior knowledge of arc3.1
  (`arc.arc`, `strings.arc`, `html.arc`, `srv.arc`, `app.arc`, `news.arc`, `pprint.arc`,
  `libs.arc`) and of Anarki (`$` Racket escape, `(a ? b 1)` optionals, `{a 1}` tables,
  `defgeneric`/`defmethod`/`defextend`, unit-test `suite`/`assert-same`).
- `dev/ef11fc996e.arc` is arc3.1's `arc.arc` itself: used as the inventory of core operators.
- No Arc file other than `dev/` and hand-written samples was read.

## Design: how Arc is told from other Lisps
1. **Two expression families.** Every expression is either *neutral* (`_n`: syntax any Lisp
   could have) or *marked* (`_m`: contains something Arc-specific). Containers exist in both
   variants (`list`/`list_m`, `if_form`/`if_form_m`, ...; the `_m` ones are aliased to the same
   node name). `source_file` = neutral top forms, then **one marked top form (required)**, then
   anything. A file with no marker is an ERROR.
   Markers: `def`/`mac`/`defop`…, `fn`/`afn`/`rfn`, `with`/`withs`, `each`/`for`/`forlen`…,
   `iflet`/`whenlet`/`caselet`/`accum`…, any `w/…` head, ~200 Arc operator names in head
   position (`prn`, `pr`, `is`, `isnt`, `no`, `aif`, `++`, `zap`, `table`, `obj`, `len`, …),
   ssyntax (`a:b`, `~a`, `a.b`, `a!b`, `a&b`, `!a`), the `_` anaphor, top-level `(= …)`,
   `($ …)`, `(require "…")`, and a string literal ending in `.arc`.
   `if`, `let`, nested `(= …)`, quotes, brackets, generic calls are neutral.
2. **Arc shapes.** `(let var val body)` takes a symbol/destructuring pattern, so
   `(let ((x 1)) …)`, `(let [x 1] …)`, newLISP `(let (x 1) …)` fail; `(fn params …)` refuses
   `[x]`; `(def name params …)` refuses Clojure `(def x 1)`; `(with (a 1 b 2) …)` flat pairs;
   parameter lists accept only symbols, nested lists, `(o x default)`, `? a 1`, `. rest`.
3. **Reserved heads** (tree-sitter 0.25 `reserved`, set `heads`, applied only to the first
   symbol of a list): `define`, `lambda`, `defun`, `defmacro`, `defn`, `setq`, `setf`, `let*`,
   `letrec`, `progn`, `begin`, `cond`, `ns`, `defvar`, `print`, `println`, `display`, `import`,
   `module`, … plus stanza names of s-expression data formats (KiCad, WebAssembly text, dune,
   SMT-LIB, GCC machine descriptions). Not reserved as parameters/arguments (arc.arc has a
   parameter called `ns`), nor inside `'(…)` quoted data.
4. **Lexicon.** No `#t`/`#f`, `#'f`, `#(…)`, `:keyword`, `#lang`, `^meta`, `@x`, `\c`,
   `&rest`, `set!`/`swap!` (a `!` must be followed by a name), no symbol starting with a digit.
   A `[…]` body cannot start with a literal (so `[1 2 3]`, `["a" "b"]` fail).
   Top level accepts only parenthesised forms.
5. Inside `($ …)` (Anarki's Racket escape) anything bracket-balanced is accepted (`raw_atom`).

No external scanner. No catch-all rule outside `($ …)`.

## Iterations (dev clean / 9, neg clean / 400)
1. First version (families, shapes, reserved heads, ssyntax): 6/9, 0/400.
2. `':` quoted lone colon, `,@args` in pattern position (`(let ,@args)`): 7/9.
3. `(with ,@args)`: 8/9, 0/400.
4. Strings split into `string_content`/`escape_sequence`, `builtin` head node (hello-world now
   has 5 named kinds), `{…}` table literal, bracket head restriction, more reserved heads,
   `declare` un-reserved (news.arc uses it): 8/9, 0/400.
5. Numbers `.5`, symbols may not start with a digit (`[1 2 3]` was lexing `1` as a symbol),
   immediate ssyntax operators get lexical precedence so `x.0` stays ssyntax: 8/9.
6. Shapes checked against arc.arc signatures (`noisy-each` etc. moved to plain calls): 8/9.
7. `require` shape, `_.0` (anaphor as ssyntax head), reservation removed from the ssyntax head
   (it leaked into argument position: `(apply + ns)` failed): 8/9, 0/400.
8. Quoted data family (`'(let 2 with 1 …)` in pprint.arc, `'(lambda …)`), `.arc` strings mark
   inside quoted lists (libs.arc), ssyntax names (`(defop news.css req …)`), weak marker names
   pruned (`after`, `cut`, `thread`, `up`, `down`, `on`, `point`, …): 8/9, 0/400.
9. Leading-dot `.a` dropped (Clojure `(.method x)`), data-format heads reserved, top level
   limited to paren forms: 8/9, 0/400.

## Dev set
- Only 9 files are present in `dev/` (the order says 10).
- 8 parse cleanly.
- `5017ef6412.arc` does not, on purpose: it is not Arc code but a Metamath-like proof
  database written as s-expressions (`($c + = -> term wff TT)`, `($a tze nil nil (term 0))`),
  presumably read as data by an Arc program. It contains no Arc construct at all (no def, no
  ssyntax, no Arc operator); accepting it would mean accepting any s-expression file.

## Neg set
0 / 400 parse cleanly. The Lisp-like ones (Scheme x4, Clojure/ClojureScript, Extempore, Emacs
EDE data, newLISP/CL hello-worlds `(print "Hello World")`, `(DISPLAY …)`) fail on reserved
heads, keywords, or the missing marker.

## Known holes
False accepts (other Lisps that would parse):
- Files that are also valid Arc token-for-token: Clojure `(prn "hi")`, `(pr x)`; small
  scripts made only of neutral calls plus one marker word (`(len x)` in Hy, PicoLisp
  `(for N 10 …)`, a CLOS-only file of `defmethod`s without keywords).
- Any s-expression data whose atoms contain `.`/`:`/`!` inside a name (`F.SilkS`, `foo.bar`,
  `sys:load`) and that uses none of the reserved heads and no `:keyword`.
False rejects (Arc that fails):
- Files with no Arc-specific construct (pure data, `(load "foo")`-only scripts, only calls to
  user functions).
- Arc code calling a user function named like a reserved head (`(print x)`, `(rule …)` is
  fine, `(module …)`, `(import …)`, `(ns 0)`), or emitting Scheme through a quasiquote
  `` `(lambda …) `` (plain quote is fine).
- Top-level atoms or quoted forms; `.a` get-ssyntax; `#t`/`#f`/`#;`/`#rx""` outside `($ …)`;
  symbols starting with a digit (`1+`); `(o)` as first destructured name; special-form
  keywords used with another shape in code (`(for 1 2)`, `(each)`); Anarki keyword-ish
  symbols starting with `:`.
