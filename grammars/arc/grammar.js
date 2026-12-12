/**
 * Tree-sitter grammar for Arc (Paul Graham's Lisp dialect; arc3.1 / Anarki).
 *
 * Design (see NOTES.md):
 *  - Every expression exists in two families: "neutral" (`_n`, syntax shared
 *    with other Lisps) and "marked" (`_m`, contains at least one Arc-specific
 *    construct).  A file must contain at least one marked top-level form.
 *  - Arc core forms are distinct rules with Arc's own shapes (`def name
 *    params body`, `let var val body`, `with (a 1 b 2) body`, ...), so the
 *    Scheme / Common Lisp / Clojure shapes of the same heads do not parse.
 *  - Definition heads of other Lisps (`define`, `defun`, `lambda`, `defn`,
 *    `setq`, ...) are reserved words in head position.
 *  - Reader syntax of other Lisps (`#t`, `#'f`, `:keyword`, `#lang`, `{}`,
 *    `set!`, `^meta`, `@deref`, `#(...)`) is simply not in the lexicon.
 */

const SYM_REST = "[^\\s()\\[\\]{}'`,;\":.!&~|\\\\]";
const SYM_FIRST = "[^\\s()\\[\\]{}'`,;\":.!&~|\\\\#@0-9]";

// (kw name params body...)
const DEF_KW = ['def', 'defmemo', 'defset', 'defhook', 'rfn', 'defextend', 'redef', 'defgeneric', 'defmethod'];
const MAC_KW = ['mac'];
const OP_KW = [
  'defop', 'defopr', 'defop-raw', 'defopr-raw', 'newsop', 'newsopr', 'adop',
  'edop', 'defopl', 'defopt', 'defopg', 'defope', 'defopa', 'newscache',
];
// (kw params body...)
const FN_KW = ['fn', 'afn'];
// (kw (var val var val ...) body...)
const WITH_KW = ['with', 'withs', 'atwith', 'atwiths'];
// (kw pattern expr...)  -- pattern is a symbol or a destructuring list
const ITER_KW = [
  'each', 'forlen', 'for', 'ontable', 'whilet', 'whiler',
];
const BIND_KW = [
  'iflet', 'whenlet', 'caselet', 'atlet', 'accum', 'summing',
];
// Arc-specific operators with an ordinary call shape.
const BUILTIN_KW = [
  // printing / io
  'prn', 'pr', 'prs', 'noisy-each', 'prt', 'prf', 'prall', 'ero', 'disp', 'writec', 'writeb',
  'readc', 'readb', 'peekc', 'readall', 'readfile', 'readfile1', 'writefile',
  'readstring1', 'tostring', 'fromstring', 'infile', 'outfile', 'instring',
  'outstring', 'inside', 'stderr', 'ensure-dir', 'dir-exists', 'file-exists',
  'mvfile', 'rmfile', 'allchars', 'filechars', 'saferead', 'flushout',
  // predicates / comparison
  'is', 'isnt', 'iso', 'isa', 'no', 'acons', 'alist', 'caris', 'carif',
  'len<', 'len>', 'dotted', 'whitec', 'nonwhite', 'alphadig', 'punc',
  // anaphora and control
  'aif', 'awhen', 'aand', 'do1', 'atomic', 'atomic-invoke', 'errsafe',
  'on-err', 'details', 'ccc', 'drain', 'nor', 'in',
  'new-thread', 'kill-thread',
  // assignment-like
  'assign', 'safeset', 'sref', 'zap', 'wipe', '++', '--', 'or=', 'pull',
  'togglemem', 'pushnew', 'scar', 'scdr',
  // functional
  'idfn', 'andf', 'orf', 'complement', 'testify', 'memo',
  'mappend', 'map1', 'trues', 'keep', 'firstn', 'nthcdr', 'tuples', 'rev',
  'mem', 'pos', 'consif', 'conswhen', 'copylist', 'alref', 'adjoin',
  'len', 'bestn', 'insort', 'insortnew', 'insert-sorted',
  'reinsert-sorted', 'mergesort', 'dedup', 'intersperse',
  'commonest', 'retrieve', 'multiple', 'reclist', 'recstring', 'trav',
  'tree-subst', 'ontree', 'treewise', 'nearest', 'avg', 'med', 'roundup',
  'rand-choice', 'rand-string', 'rand-elt', 'rand-key', 'random-elt', 'n-of',
  'uniq', 'annotate', 'rep', 'bound', 'macex', 'macex1', 'ssyntax',
  'ssexpand', 'sym', 'ellipsize', 'downcase', 'upcase', 'pluralize', 'plural',
  // tables, templates, persistence
  'table', 'obj', 'listtab', 'tablist', 'maptable',
  'fill-table', 'load-table', 'load-tables', 'read-table', 'save-table',
  'write-table', 'safe-load-table', 'deftem', 'addtem', 'inst', 'temload',
  'temloadall', 'temread', 'templatize', 'fromdisk', 'diskvar', 'disktable',
  'todisk', 'defcache', 'defs', 'xdef', 'enq', 'deq', 'qlen',
  'qlist', 'enq-limit', 'minutes-since', 'hours-since', 'days-since',
  'datestring', 'msec',
  // strings.arc
  'halve', 'positions', 'slices', 'urldecode', 'urlencode',
  'litmatch', 'endmatch', 'posmatch', 'headmatch', 'multisubst',
  'findsubseq', 'nonblank',
  // html.arc / srv.arc / app.arc
  'tag', 'gentag', 'whitepage', 'spanclass', 'pagemessage', 'trtd', 'tdr',
  'prrow', 'spacerow', 'zerotable', 'sptab', 'widtable', 'br2', 'underlink',
  'prbold', 'fontcolor', 'aform', 'arform', 'taform', 'tarform', 'afnid',
  'fnid', 'flink', 'rlinkf', 'onlink', 'linkf', 'asv', 'nsv', 'uform',
  'urform', 'get-user', 'login-page', 'defbg', 'arg',
  // Anarki unit tests
  'suite', 'suite-w/setup', 'assert-same', 'assert-t', 'assert-nil',
  'assert-error', 'assert-no-error', 'test-iso', 'register-test',
  'run-all-tests',
];

// Heads that belong to other Lisps and never to Arc.
const FOREIGN_HEADS = [
  'define', 'lambda', 'defun', 'defmacro', 'defn', 'defn-', 'setq', 'setf',
  'let*', 'letrec', 'letrec*', 'progn', 'begin', 'cond', 'defvar',
  'defparameter', 'defconstant', 'defconst', 'defcustom', 'defgroup',
  'defalias', 'defsubst', 'defstruct', 'defclass',
  'defpackage', 'in-package', 'defsystem', 'define-syntax', 'syntax-rules',
  'define-record-type', 'define-macro', 'define-values', 'define-module',
  'define-struct', 'define-library', 'use-modules', 'let-values', 'provide',
  'module', 'defonce', 'defrecord', 'defprotocol', 'defmulti', 'deftype',
  'deftest', 'defproject', 'funcall', 'mapcar', 'princ', 'terpri',
  'interactive', 'save-excursion', 'add-hook', 'use-package', 'eval-when',
  'flet', 'labels', 'dolist', 'dotimes', 'display', 'displayln', 'println',
  'print', 'printf', 'prinl', 'write-line', 'import', 'setv', 'defmain',
  'local', 'ns', 'else', 'add-to-list', 'custom-set-variables',
  'custom-set-faces', 'load-theme', 'define-key', 'setq-local', 'cl-defun',
  'defface', 'autoload', 'with-eval-after-load', 'ert-deftest', 'defsetf',
  'handler-case', 'multiple-value-bind', 'destructuring-bind',
  'with-open-file', 'make-instance', 'make-hash-table', 'gethash', 'incf',
  'decf', 'prin1', 'prog1', 'unwind-protect', 'for-each', 'let-syntax',
  'hash-ref', 'list-ref', 'string-length', 'doseq', 'when-let', 'if-let',
  'letfn', 'doto', 'global', 'defthm', 'defthmd', 'include-book',
  'define-public', 'define-fun', 'declare-fun', 'declare-const', 'set-logic',
  'set-info', 'set-option', 'check-sat', 'declare-sort', 'declare-datatypes',
  // s-expression data formats (WebAssembly text, KiCad, dune, ...)
  'func', 'assert_return', 'assert_trap', 'assert_invalid',
  'assert_malformed', 'kicad_pcb', 'kicad_sch', 'kicad_symbol_lib',
  'kicad_wks', 'footprint', 'fp_lib_table', 'sym_lib_table', 'export', 'pcb',
  'page_layout', 'library', 'executable', 'executables', 'lang',
  'jbuild_version', 'ocamllex', 'ocamlyacc', 'menhir', 'public_name',
  'libraries', 'preprocess', 'include_subdirs', 'copy_files',
  'data_only_dirs', 'define_insn', 'define_expand', 'define_split',
  'define_peephole2', 'define_constants', 'define_attr',
  'define_insn_and_split', 'define_predicate', 'define_mode_iterator',
  'define_code_iterator', 'match_operand',
  // more Lisps: Shen, Extempore, Nu, LFE
  'datatype', 'package', 'defcc', 'defprolog', 'bind-func', 'bind-val',
  'bind-type', 'bind-lib', 'function', 'include-lib',
  // upper-case Lisp
  'DEFUN', 'DEFINE', 'LAMBDA', 'SETQ', 'SETF', 'DEFMACRO', 'DEFVAR',
  'DEFPARAMETER', 'PROGN', 'COND', 'DISPLAY', 'PRINT', 'PRINC', 'FORMAT',
  'LET*', 'DEFSTRUCT', 'DEFCLASS', 'LOOP', 'DOLIST', 'DOTIMES',
  'null?', 'eq?', 'eqv?', 'equal?', 'pair?', 'zero?', 'string?', 'symbol?',
  'number?', 'list?', 'procedure?', 'string-append', 'vector-ref',
  'call-with-current-continuation', 'call/cc', 'recur', 'lambda*', 'define*',
  'fset', 'defadvice', 'eval-after-load', 'setq-default', 'global-set-key',
  'de', 'defmodule', 'defrule', 'deffunction',
  'deftemplate', 'deffacts', 'defglobal', 'printout',
];

const KEYWORDS = [
  ...DEF_KW, ...MAC_KW, ...OP_KW, ...FN_KW, ...WITH_KW, ...ITER_KW, ...BIND_KW,
  'if', 'let', '=', '$', 'require',
];

module.exports = grammar({
  name: 'arc',

  word: $ => $.symbol,

  extras: $ => [/\s/, $.comment, $.block_comment],

  reserved: {
    global: _ => [],
    heads: _ => FOREIGN_HEADS,
  },

  rules: {
    // At least one top-level form must carry something specifically Arc.
    source_file: $ => seq(
      optional($.shebang),
      optional($._foreign),
      repeat($._top_n),
      $._top_m,
      repeat(choice($._top_n, $._top_m)),
    ),

    // Never matches; it only turns the foreign heads into tokens so that they
    // can be reserved in head position.
    _foreign: $ => seq(/\x00\x01\x00/, choice(...FOREIGN_HEADS)),

    _top_n: $ => choice($.list, $.if_form, $.let_form),
    _top_m: $ => choice($._m_form, alias($.assignment_top, $.assignment)),

    // ---------------------------------------------------------------- families
    _any: $ => choice($._n, $._m),
    _ns: $ => repeat1($._n),
    _anys: $ => repeat1($._any),

    _n_literal: $ => choice($.number, $.string, $.character),
    _n_compound: $ => choice(
      $._piped,
      $.list, $.if_form, $.let_form,
      $.quote, $.quasiquote, $.unquote, $.unquote_splicing,
      $.bracket_function, $.table_literal,
    ),
    _n_nosym: $ => choice($._n_literal, $._n_compound),
    _n: $ => choice($.symbol, $._n_nosym, $.assignment),

    _m_form: $ => choice(
      alias($.list_m, $.list),
      alias($.if_form_m, $.if_form),
      alias($.let_form_m, $.let_form),
      $.definition, $.macro_definition, $.operator_definition,
      $.function, $.with_form, $.iteration, $.binding_form,
      $.with_macro, $.builtin_call, $.racket_escape, $.require_form,
    ),
    _m: $ => choice($._m_other, alias($.assignment_m, $.assignment)),
    _m_other: $ => choice(
      $._m_form,
      $.anaphor, $.ssyntax, alias($.arc_path, $.string),
      alias($.quote_m, $.quote),
      alias($.quasiquote_m, $.quasiquote),
      alias($.unquote_m, $.unquote),
      alias($.unquote_splicing_m, $.unquote_splicing),
      alias($.bracket_function_m, $.bracket_function),
      alias($.table_literal_m, $.table_literal),
    ),

    // tails of a parenthesised form: neutral / marked / anything
    _rest_n: $ => choice(
      seq($._ns, optional(seq('.', $._n))),
      seq('.', $._n),
    ),
    _rest_m: $ => choice(
      seq(optional($._ns), $._m, optional($._anys), optional(seq('.', $._any))),
      seq(optional($._ns), '.', $._m),
    ),
    _rest_a: $ => choice(
      seq($._anys, optional(seq('.', $._any))),
      seq('.', $._any),
    ),

    // ------------------------------------------------------------ generic list
    _head: $ => choice(reserved('heads', $.symbol), $._n_nosym),

    list: $ => seq('(', optional(seq($._head, optional($._rest_n))), ')'),
    list_m: $ => seq('(', choice(
      seq(choice($._m, alias($.ssyntax_kw, $.ssyntax)), optional($._rest_a)),
      seq($._head, $._rest_m),
    ), ')'),

    // ------------------------------------------- forms shared with other Lisps
    if_form: $ => seq('(', 'if', optional($._rest_n), ')'),
    if_form_m: $ => seq('(', 'if', $._rest_m, ')'),

    // (let var val body...)  -- one binding, no binding list
    let_form: $ => seq('(', 'let', field('pattern', $._pattern_s), optional($._rest_n), ')'),
    let_form_m: $ => seq('(', 'let', field('pattern', $._pattern_s), $._rest_m, ')'),

    // (= place val ...) is Arc at top level, only "numeric equal" look-alike below
    assignment: $ => seq('(', '=', optional($._rest_n), ')'),
    assignment_m: $ => seq('(', '=', $._rest_m, ')'),
    assignment_top: $ => seq('(', '=', optional($._rest_a), ')'),

    // --------------------------------------------------------------- Arc forms
    definition: $ => seq(
      '(', choice(...DEF_KW),
      field('name', $._name), field('parameters', $._pattern_s),
      optional($._rest_a), ')'),

    macro_definition: $ => seq(
      '(', 'mac',
      field('name', $._name), field('parameters', $._pattern_s),
      optional($._rest_a), ')'),

    operator_definition: $ => seq(
      '(', choice(...OP_KW),
      field('name', $._name), field('parameters', $._pattern_s),
      optional($._rest_a), ')'),

    function: $ => seq(
      '(', choice(...FN_KW), field('parameters', $._pattern_s),
      optional($._rest_a), ')'),

    with_form: $ => seq(
      '(', choice(...WITH_KW), choice($.bindings, $._unq, $._unq_splice),
      optional($._rest_a), ')'),

    bindings: $ => seq('(', repeat(choice(
      seq($._pattern, $._any),
      $._unq_splice,
    )), ')'),

    iteration: $ => seq(
      '(', choice(...ITER_KW), field('pattern', $._pattern_s),
      optional($._rest_a), ')'),

    binding_form: $ => seq(
      '(', choice(...BIND_KW), field('pattern', $._pattern_s),
      optional($._rest_a), ')'),

    // (w/uniq (a b) ...), (w/infile in file ...), (w/stdout (stderr) ...)
    with_macro: $ => seq('(', $.with_keyword, optional($._rest_a), ')'),
    with_keyword: _ => token(prec(1, new RegExp('w/' + SYM_REST + '+'))),

    builtin_call: $ => seq('(', $.builtin, optional($._rest_a), ')'),
    builtin: _ => choice(...BUILTIN_KW),

    // (require "lib/re.arc") or (require 'lib/re.arc); not (require 'feature)
    // nor (require racket/list).
    require_form: $ => seq('(', 'require', repeat1(choice(
      $.string, alias($.arc_path, $.string), alias($.quote_m, $.quote),
    )), ')'),

    // Anarki: ($ racket-code)
    racket_escape: $ => seq('(', '$', repeat($._raw), ')'),
    _raw: $ => choice(
      $.raw_atom, $.string, $.character,
      seq(choice("'", '`', ',', ',@'), $._raw),
      $.raw_list,
    ),
    raw_list: $ => choice(
      seq('(', repeat($._raw), ')'),
      seq('[', repeat($._raw), ']'),
    ),
    raw_atom: _ => /[^\s()\[\]{}"';`,]+/,

    // ------------------------------------------------------ names and patterns
    _unq: $ => choice($.unquote, alias($.unquote_m, $.unquote)),
    _unq_splice: $ => choice(
      $.unquote_splicing, alias($.unquote_splicing_m, $.unquote_splicing)),

    _name: $ => choice($.symbol, $._piped, $._unq, $.ssyntax),

    _pattern: $ => choice($.symbol, $.parameters, $._unq),
    _pattern_s: $ => choice($._pattern, $._unq_splice),

    parameters: $ => seq(
      '(',
      repeat(choice($._pattern, $.optional_parameter, $._unq_splice)),
      optional(seq('?', repeat(seq($.symbol, $._any)))),
      optional(seq('.', choice($.symbol, $._unq))),
      ')'),

    optional_parameter: $ => seq(
      '(', 'o', field('name', choice($.symbol, $._unq)), optional($._any), ')'),

    // ----------------------------------------------------------- reader macros
    // Quoted data: heads are not operators there, so neither the form shapes
    // nor the reserved heads apply.
    quote: $ => seq("'", choice($._d, alias(choice(':', '&'), $.symbol))),
    quote_m: $ => seq("'", $._dm),
    _d: $ => choice(
      $.symbol, $._n_literal, $._piped, alias($.data_list, $.list),
      $.quote, $.quasiquote, $.unquote, $.unquote_splicing,
      $.bracket_function, $.table_literal,
    ),
    _dm: $ => choice(
      $.ssyntax, alias($.arc_path, $.string), alias($.data_list_m, $.list),
      alias($.quote_m, $.quote),
      alias($.quasiquote_m, $.quasiquote),
      alias($.unquote_m, $.unquote),
      alias($.unquote_splicing_m, $.unquote_splicing),
      alias($.bracket_function_m, $.bracket_function),
      alias($.table_literal_m, $.table_literal),
    ),
    _ds: $ => repeat1($._d),
    _das: $ => repeat1(choice($._d, $._dm)),
    data_list: $ => seq('(', optional($._ds), optional(seq('.', $._d)), ')'),
    data_list_m: $ => seq('(', choice(
      seq(optional($._ds), $._dm, optional($._das),
        optional(seq('.', choice($._d, $._dm)))),
      seq(optional($._ds), '.', $._dm),
    ), ')'),
    quasiquote: $ => seq('`', $._n),
    quasiquote_m: $ => seq('`', $._m),
    unquote: $ => seq(',', $._n),
    unquote_m: $ => seq(',', $._m),
    unquote_splicing: $ => seq(',@', $._n),
    unquote_splicing_m: $ => seq(',@', $._m),

    // [f _ x]  ==  (fn (_) (f _ x))
    // The body is a call, so it cannot start with a literal (which is what
    // tells it from a Clojure vector or a Racket bracket of data).
    _bracket_head: $ => choice($.symbol, $._n_compound),
    bracket_function: $ => seq('[', optional(seq($._bracket_head, optional($._ns))), ']'),
    bracket_function_m: $ => seq('[', choice(
      seq($._m, optional($._anys)),
      seq($._bracket_head, optional($._ns), $._m, optional($._anys)),
    ), ']'),

    // Anarki: {a 1 b 2}
    table_literal: $ => seq('{', optional($._ns), '}'),
    table_literal_m: $ => seq('{', optional($._ns), $._m, optional($._anys), '}'),

    anaphor: _ => '_',

    // ----------------------------------------------------------------- ssyntax
    // a:b  ~a  a.b  a!b  a&b   (only inside what would otherwise be a symbol)
    ssyntax: $ => choice(
      seq(choice($.symbol, $.anaphor), $._ss_rest),
      seq($._ss_prefix, $._ss_part, optional($._ss_rest)),
    ),
    ssyntax_kw: $ => seq($._kw_any, $._ss_rest),
    _kw_any: $ => choice(...KEYWORDS, $.builtin, $.with_keyword),

    _ss_prefix: $ => choice($.negation, $.quoted_get),
    negation: _ => '~',
    quoted_get: _ => '!',

    _ss_rest: $ => repeat1(seq(
      choice(
        alias(token.immediate(prec(2, ':')), $.compose),
        alias(token.immediate(prec(2, '.')), $.call),
        alias(token.immediate(prec(2, '!')), $.quoted_call),
        alias(token.immediate(prec(2, '&')), $.andf),
      ),
      optional(alias(token.immediate('~'), $.negation)),
      $._ss_part,
    )),
    _ss_part: $ => alias(token.immediate(new RegExp(SYM_REST + '+')), $.symbol),

    // ------------------------------------------------------------------- atoms
    symbol: _ => new RegExp(SYM_FIRST + SYM_REST + '*'),
    _piped: $ => alias(/\|[^|\n]*\|/, $.symbol),

    number: _ => token(prec(1, /[+-]?(\d+(\.\d+)?|\.\d+)([eE][+-]?\d+)?(\/\d+)?/)),

    string: $ => seq(
      '"',
      repeat(choice($.string_content, $.escape_sequence)),
      token.immediate('"')),
    string_content: _ => token.immediate(prec(1, /[^"\\]+/)),
    escape_sequence: _ => token.immediate(/\\(.|\n)/),
    arc_path: _ => token(prec(2, /"[^"\\\s]*\.arc"/)),

    character: _ => token(/#\\([a-zA-Z0-9]+|.|\n)/),

    comment: _ => token(/;[^\n]*/),
    block_comment: _ => token(/#\|[^|]*\|+([^#|][^|]*\|+)*#/),
    shebang: _ => token(/#![^\n]*/),
  },
});
