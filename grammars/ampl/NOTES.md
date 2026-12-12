# tree-sitter-ampl: work log

Grammar name `ampl`, exported symbol `tree_sitter_ampl`, no external scanner.

## Sources

The grammar follows the language definitions below. They were not re-fetched
during this session; the rules were written from prior knowledge of these
documents and then checked against `dev/` and hand-written test files.

- AMPL book (Fourer, Gay, Kernighan), Appendix A "AMPL Reference Manual":
  https://ampl.com/wp-content/uploads/Appendix-A-AMPL-Reference-Manual-AMPL-Book.pdf
  (book index: https://ampl.com/learn/ampl-book/)
- GNU MathProg reference (GLPK `doc/gmpl.pdf`, "Modeling Language GNU MathProg"):
  https://www.gnu.org/software/glpk/ (also mirrored at
  https://www.cs.unb.ca/~bremner/docs/glpk/gmpl.pdf)

## Design

- A file is a flat list of statements: declarations, commands, data statements.
- Data-mode `set` / `param` / `var` statements are accepted everywhere, because
  pure `.dat` files have no `data;` header. `param n := 15;` is therefore both a
  declaration and a data statement; the two forms share a prefix and are
  separated by GLR (declaration preferred through `prec.dynamic`).
- `{ ... }` is one node (`indexing`) for indexing expressions and set literals;
  a dummy binding `i in S` is an ordinary `in` binary expression. This removes
  the classic indexing / set-expression ambiguity.
- Operator precedence follows Appendix A, section A.4.
- Keywords are contextual (tree-sitter keyword extraction), so `diff`, `data`,
  `count`, `interval` etc. remain usable as names where no keyword is expected.
- `> file` after `display` / `printf` is normally absorbed as a comparison
  (`x > out.txt` is a well-formed expression); explicit `redirection` nodes
  exist for `>>`, for `> ./path`, and for `solve` / `expand`-style commands.

## Iterations

| # | change | dev clean | neg clean |
|---|--------|-----------|-----------|
| 1 | first full grammar (4 generate rounds to settle conflicts) | 12/12 | 0/400 accepted (2 comment-only files parse, see below) |
| 2 | MathProg comma before relational operator, `(tr)` before table header, `==> ... else`, `solve > file`, `cd ..` | 12/12 | 0/400 |
| 3 | GLR for `-`/`+` at the start of data values (`param x := -5 3;`), parenthesised indexed items | 12/12 | 0/400 |
| 4 | removed non-reserved keywords (`count`, `alldiff`, `atmost`, `numberof`, `interval`), allowed `f (x)` with a space, BOM as extra | 12/12 | 0/400 |
| 5 | named `symbol` / `data_assign` nodes so small data files show >= 5 node kinds | 12/12 | 0/400 |

Besides `dev/`, about 250 hand-written statements (AMPL book style model, run
script, data file, MathProg model) parse cleanly.

## Declared conflicts (GLR)

- `[_expression, _data_value]`, `[unary_expression, data_sign]`: model form vs
  data form of `set` / `param` / `var`.
- `[_expression, indexed_item]`: `{i in S} x[i]` (indexing prefix) vs `{...}` as
  a set expression in argument lists.
- `[table_key, interval]`: `[a, b]` in a table declaration.

## dev files

All 12 are valid AMPL or MathProg; none is mislabelled or truncated.
`491b7edeeb.mod` uses `include` inside a data statement and `param x = 0.85;`
after `data;`, both accepted.

## neg files

No file is accepted. Two parse without error but contain only comments, so they
have 2 node kinds and fail the ">= 5 kinds" check:
`59a25e8ac057` (`#` and `/** */` comments only) and `7fd130742e6b` (a Pure Data
patch whose every line starts with `#`). A comment-only file is valid AMPL.

## Left out / known gaps

- Logic and constraint-programming operators `count`, `alldiff`, `atmost`,
  `atleast`, `exactly`, `numberof` (not reserved words, would steal names).
- Half-open intervals `interval [a, b)`, `(a, b]`, and `integer [a, b]`.
- Table field form `{j in S} <expr ~ (name)>`; `set` data with `default`.
- Loop names are accepted, but statement keywords cannot be constraint names
  when `subject to` is omitted (`load {b in BUS}: ...` fails).
- Identifiers starting with a digit or containing non-ASCII letters;
  backslash line continuation outside strings.
- In data, an unquoted symbol that is also a binary keyword (`in`, `by`,
  `mod`, ...) in second position of the first row; symbols such as `10:30`.
- Structurally unavoidable false accept: a file made only of `name: expr;`
  lines is a valid list of constraints declared without `subject to`.

# Iteration 2 (after the judge's verdict: 12/12 dev, 3/5 held-out)

## Sources (fetched this time and read section by section)

- AMPL Reference Manual, Appendix A of the AMPL book (2003 edition), copy at
  https://discopt.ovgu.de/teaching/model/AMPLBUCH/AMPL-RefMan.pdf
  (the ampl.com PDF URLs answered with an HTML page). Sections A.1 - A.22.
- "Modeling Language GNU MathProg - Language Reference" (GLPK 5.0,
  `doc/gmpl.pdf`), taken from https://ftp.gnu.org/gnu/glpk/glpk-5.0.tar.gz.
  Only `doc/gmpl.pdf` was extracted; the archive (which also holds example
  models) was deleted unread.

## What the references showed was wrong or missing in iteration 1

- Data statements: `:=` is optional in both languages
  (`set month "Jan", "Feb";`, `param cost [iron] .025 [nickel] .03;`,
  `param init_stock [*] iron 7.32, nickel 35.8;`); `:` may appear inside a
  template; commas are allowed in the tabbing header; `defaultsym` /
  `nodefaultsym`; `var` data in tabbing form; `set ... default`.
- Unquoted data symbols are "characters that may occur in a name or number":
  `1st`, `2010-01-31`, `New-York`, plus words that are keywords elsewhere.
- Names are made of Unicode letters; a newline inside a literal and line
  breaks may be escaped with a backslash; literals do not use backslash
  escapes, so `'C:\temp\'` is a complete literal.
- MathProg: `display: items`, `printf: fmt`, `for domain : statement`,
  `!in` / `!within`, alias string in `table`, `check;`.
- AMPL: `{if cond}` indexing, `interval`/`integer` with open or half-open
  brackets, table arrows `->` and `<->`, `problem` with `environ` and suffix
  initialisations, `environ {idx} name := name`, `function` with alias,
  argument list, `pipe` literal list and `format`, `reset function`,
  `delete check n`, `break all`, option names `env.name`, `$$name`,
  blocks `{ ... }` as compound commands, `product`.

## Changes

- Data and model forms of `set`/`param`/`var` now fork right after the entity
  name (conflicts `[*_declaration, data_name]`), so the data form has its own
  token set: `_data_symbol` covers digits-first symbols, dates, times and
  keyword-like words. The body of a data statement is a free sequence of
  values, tuples/templates, `:`, `:=`, `(tr)`, `,` and `include file`.
- Redirection: argument lists of `display`/`print`/`printf`/`read` are
  right-recursive with the redirection at the tail, and an unquoted file name
  is one `path` token (`> results/2020.txt`, `> ../out/res-1.csv`). On equal
  length a name or number wins, so `display x > y;` stays a comparison.
- Non-reserved words usable as names: `prod`, `count`, `alldiff`, `atmost`,
  `atleast`, `exactly`, `numberof`, `interval` (operators) and 36 command
  keywords as names of constraints written without `subject to`
  (`load {b in BUS}: ...`).
- Logic operators `count`, `alldiff`, `atmost`, `atleast`, `exactly`,
  `numberof`; intervals; `{if cond}`; `!in`, `!within`.
- Backslash-newline, NBSP, BOM and Ctrl-Z are extras; identifiers accept
  non-ASCII letters; string literals in four forms (with and without
  backslash escapes).
- Lesson recorded: tree-sitter resolves a shift/reduce conflict silently when
  the two sides have different static precedence, so a declared conflict only
  forks when the precedences are equal. This had hidden the data form of
  `param x := -5 3;` in iteration 1 and the `>` redirection in this one.

## Results

- dev: 12/12 clean.
- neg: 0/400 accepted (the same two comment-only files parse, 2 node kinds).
- Own tests: about 330 statements in 4 snippet files plus 10 small files
  (book-style model, run script, data file, MathProg model, continuation
  lines, BOM, Ctrl-Z, non-ASCII names, 35,000-line data file), all clean.
- Declared conflicts: 6.

## Not supported (decided)

- Table fields `indexing < spec, ... >` and `indexing (spec ~ col, ...)`.
- `redeclare check n ...`; the debugger commands `step`, `skip`, `next`,
  `cont`; `read ... < -`.
- Names that start with a digit in model text (allowed by A.1, never seen);
  in data they are covered.
- `sum`, `min`, `max`, `card`, `setof`, `exists`, `forall` used as entity
  names (non-reserved in MathProg only).
- A top-level comparison in a `display`/`printf` argument whose right side
  begins like a file name and continues (`display x > y.val, z;`): the right
  side is taken as a file name.
- Still accepted by construction: `name: expr;` files, and now also
  `set a b c;` / `param a b c;` (valid data statements without `:=`).
