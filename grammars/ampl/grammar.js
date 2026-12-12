/**
 * Tree-sitter grammar for AMPL (A Mathematical Programming Language) and its
 * close dialect GNU MathProg (GMPL).
 *
 * Based on the AMPL Reference Manual (Appendix A of Fourer, Gay & Kernighan,
 * "AMPL: A Modeling Language for Mathematical Programming") and on the GLPK
 * manual "Modeling Language GNU MathProg - Language Reference".
 *
 * A file is a sequence of statements: model declarations, commands and
 * data-mode statements. Data-mode `set`/`param`/`var` statements are accepted
 * everywhere (a pure `.dat` file needs no `data;` header). The model form and
 * the data form of such a statement fork right after the entity name (GLR),
 * so that each form is tokenised by its own rules: in data mode an unquoted
 * symbol may be `1st`, `2010-01-31`, `10:30`, `New-York`, `in` ...
 */

/* eslint-disable no-undef */

// Operator precedence, lowest to highest (AMPL Reference Manual, table A-1;
// MathProg reference, sections 3.1.10, 3.4.10 and 3.5.6).
const PREC = {
  complements: 1,
  conditional: 2,
  implies: 3,
  or: 4,
  quantifier: 5,
  and: 6,
  compare: 7,
  in: 8,
  within: 9,
  not: 10,
  union: 11,
  inter: 12,
  cross: 13,
  range: 14,
  concat: 15,
  additive: 16,
  iterated: 17,
  multiplicative: 18,
  unary: 19,
  power: 20,
  postfix: 21,
};

const commaSep1 = rule => seq(rule, repeat(seq(',', rule)));
const commaSep = rule => optional(commaSep1(rule));

const RELOP = ['<', '<=', '=', '==', '!=', '<>', '>=', '>'];

// Predefined words that are not reserved: they stay usable as entity names.
const SOFT_OPERATORS = [
  'prod', 'count', 'alldiff', 'atmost', 'atleast', 'exactly', 'numberof',
  'interval',
];

// Command keywords that may still name a constraint declared without
// `subject to` (`load {b in BUS}: ...`).
const SOFT_COMMANDS = [
  'load', 'unload', 'reload', 'call', 'shell', 'show', 'delete', 'purge',
  'update', 'reset', 'fix', 'unfix', 'drop', 'restore', 'expand',
  'solexpand', 'xref', 'objective', 'solve', 'node', 'arc', 'table',
  'problem', 'function', 'suffix', 'environ', 'end', 'break', 'continue',
  'quit', 'exit', 'let', 'option', 'options', 'write', 'solution',
];

const LETTER = 'A-Za-z_\\u00AA-\\u1FFF\\u2070-\\uFEFE';

module.exports = grammar({
  name: 'ampl',

  word: $ => $.identifier,

  extras: $ => [/\s/, /\u00A0/, /\uFEFF/, /\x1A/, /\\\r?\n/, $.comment],

  supertypes: $ => [$._expression],

  conflicts: $ => [
    // model declaration vs data statement: fork after the entity name
    [$.set_declaration, $.data_name],
    [$.param_declaration, $.data_name],
    [$.var_declaration, $.data_name],
    // `{i in S} x[i]`: indexing prefix vs `{...}` as a set expression
    [$._expression, $.indexed_item],
    [$.table_key, $.interval],
    [$._name, $.interval],
  ],

  rules: {
    source_file: $ => repeat($._statement),

    _statement: $ => choice(
      $._declaration,
      $._data_statement,
      $._command,
      $.block,
      $.empty_statement,
    ),

    empty_statement: _ => ';',

    // ------------------------------------------------------------------
    // Lexical elements (order matters: on equal length the earlier token
    // wins, so names and numbers come before the wider data/file tokens)
    // ------------------------------------------------------------------

    identifier: _ => new RegExp(`[${LETTER}][${LETTER}0-9]*`),

    _numeral: _ => token(choice(
      /\d+(\.\d+)?([eEdD][+-]?\d+)?/,
      /\.\d+([eEdD][+-]?\d+)?/,
      /\d+\.[eEdD][+-]?\d+/,
    )),

    number: $ => choice(
      $._numeral,
      seq($._numeral, token.immediate('.')),
    ),

    _signed_numeral: _ => token(seq(
      /[+-]/,
      choice(/\d+\.?\d*([eEdD][+-]?\d+)?/, /\.\d+([eEdD][+-]?\d+)?/),
    )),

    // unquoted file name next to an expression position (`> out/x.txt`)
    path: _ => /[A-Za-z0-9_.\/\\~$%+:-]+/,

    // unquoted symbol of a data statement: "characters that may occur in a
    // name or number" (A.12.1), plus an inner colon for times
    _data_symbol: _ => token(choice(
      new RegExp(`[${LETTER}0-9][${LETTER}0-9.+\\-]*(:[${LETTER}0-9.+\\-]+)*`),
      new RegExp(`[.+\\-][${LETTER}0-9.+\\-]+(:[${LETTER}0-9.+\\-]+)*`),
    )),

    // Quotes are doubled inside a literal (A.1). Backslash escapes are also
    // tolerated; the last two forms cover literals ending in a backslash.
    string: _ => token(choice(
      /"([^"\\\n]|\\(.|\r?\n)|"")*"/,
      /'([^'\\\n]|\\(.|\r?\n)|'')*'/,
      /"([^"\n]|"")*"/,
      /'([^'\n]|'')*'/,
    )),

    comment: _ => token(choice(
      /#[^\n]*/,
      /\/\*[^*]*\*+([^/*][^*]*\*+)*\//,
    )),

    // file name after include / model / data / commands / cd
    filename: _ => /[^\s;"'()]+/,

    // ------------------------------------------------------------------
    // Model declarations (A.5 - A.11, A.13; MathProg chapter 4)
    // ------------------------------------------------------------------

    _declaration: $ => choice(
      $.set_declaration,
      $.param_declaration,
      $.var_declaration,
      $.arc_declaration,
      $.node_declaration,
      $.objective_declaration,
      $.constraint_declaration,
      $.check_statement,
      $.table_declaration,
      $.problem_declaration,
      $.suffix_declaration,
      $.function_declaration,
      $.environ_declaration,
    ),

    alias: $ => $.string,

    set_declaration: $ => prec.dynamic(2, seq(
      'set',
      field('name', $.identifier),
      optional($.alias),
      optional($.indexing),
      repeat(seq(optional(','), $.set_attribute)),
      ';',
    )),

    set_attribute: $ => prec.left(PREC.compare, choice(
      seq('dimen', $.number),
      seq('within', $._expression),
      seq(choice(':=', '='), $._expression),
      seq('default', $._expression),
      seq(choice('ordered', 'circular'),
        optional(seq('by', optional('reversed'), $._expression))),
    )),

    param_declaration: $ => prec.dynamic(2, seq(
      'param',
      field('name', $.identifier),
      optional($.alias),
      optional($.indexing),
      repeat(seq(optional(','), $.param_attribute)),
      ';',
    )),

    param_attribute: $ => prec.left(PREC.compare, choice(
      'integer',
      'binary',
      'symbolic',
      'logical',
      seq(choice(...RELOP), $._expression),
      seq('in', $._expression),
      seq(':=', $._expression),
      seq('default', $._expression),
    )),

    var_declaration: $ => prec.dynamic(2, seq(
      'var',
      field('name', $.identifier),
      optional($.alias),
      optional($.indexing),
      repeat(seq(optional(','), $.var_attribute)),
      ';',
    )),

    var_attribute: $ => prec.left(PREC.compare, choice(
      'integer',
      'binary',
      'symbolic',
      seq(choice('>=', '<=', '=', '=='), $._expression),
      seq(':=', $._expression),
      seq('default', $._expression),
      seq('in', $._expression),
      $.network_attribute,
      $.suffix_initialization,
    )),

    // coeff / cover / obj (var) and from / to (arc) phrases
    network_attribute: $ => prec.left(PREC.compare, seq(
      choice('coeff', 'cover', 'obj', 'from', 'to'),
      choice($._expression, $.indexed_item),
      optional($._expression),
    )),

    suffix_initialization: $ => prec.left(PREC.compare, seq(
      'suffix', $.identifier, $._expression,
    )),

    arc_declaration: $ => seq(
      'arc',
      field('name', $.identifier),
      optional($.alias),
      optional($.indexing),
      repeat(seq(optional(','), $.var_attribute)),
      ';',
    ),

    node_declaration: $ => seq(
      'node',
      field('name', $.identifier),
      optional($.alias),
      optional($.indexing),
      optional(seq(':', $._expression)),
      ';',
    ),

    objective_declaration: $ => seq(
      choice('minimize', 'maximize'),
      field('name', $.identifier),
      optional($.alias),
      optional($.indexing),
      optional(seq(':', $._expression)),
      repeat(seq(optional(','), $.suffix_initialization)),
      ';',
    ),

    subject_to: _ => choice(
      seq('subject', 'to'),
      seq('subj', 'to'),
      's.t.',
    ),

    constraint_declaration: $ => choice(
      seq(
        $.subject_to,
        field('name', $.identifier),
        optional($.alias),
        optional($.indexing),
        repeat($.constraint_attribute),
        optional(seq(':', $._expression)),
        repeat(choice($.comma_relation, seq(optional(','), $.suffix_initialization))),
        ';',
      ),
      // the `subject to` keyword is optional when a body follows
      seq(
        field('name', choice(
          $.identifier,
          alias(choice(...SOFT_COMMANDS), $.identifier),
        )),
        optional($.alias),
        optional($.indexing),
        repeat($.constraint_attribute),
        ':',
        $._expression,
        repeat(choice($.comma_relation, seq(optional(','), $.suffix_initialization))),
        ';',
      ),
    ),

    // MathProg allows a comma before the relational operator:
    //   s.t. r: x + y + z, >= 0, <= 1;
    comma_relation: $ => prec.left(PREC.compare, seq(
      ',', choice('<=', '>=', '=', '=='), $._expression,
    )),

    constraint_attribute: $ => prec.left(PREC.compare, seq(
      choice(':=', 'default'), $._expression,
    )),

    check_statement: $ => seq(
      'check',
      optional(choice(
        seq($.indexing, ':', $._expression),
        seq(optional(':'), choice($._expression, $.indexed_item)),
      )),
      ';',
    ),

    // table declarations (AMPL A.13, MathProg 4.11)
    table_declaration: $ => seq(
      'table',
      field('name', $.identifier),
      repeat($._table_argument),
      optional(seq($.indexing, repeat($._table_argument))),
      optional(seq(choice('IN', 'OUT', 'INOUT'), repeat($._table_argument))),
      ':',
      commaSep1($.table_field),
      ';',
    ),

    _table_argument: $ => choice($.string, $.parenthesized_expression),

    table_field: $ => choice(
      seq(
        optional(seq($._expression, choice('<-', '->', '<->'))),
        $.table_key,
      ),
      seq(
        choice($._expression, $.indexed_item),
        optional(seq('~', $._column_name)),
        optional(choice('IN', 'OUT', 'INOUT')),
      ),
    ),

    table_key: $ => seq(
      '[',
      commaSep1(seq($._expression, optional(seq('~', $._column_name)))),
      ']',
    ),

    _column_name: $ => choice($.identifier, $.string, $.parenthesized_expression),

    problem_declaration: $ => seq(
      'problem',
      optional(seq(
        field('name', $.identifier),
        optional($.indexing),
        optional(seq('environ', $._expression)),
        repeat(seq(optional(','), $.suffix_initialization)),
        optional(seq(':', commaSep1(choice($._expression, $.indexed_item)))),
      )),
      optional($.redirection),
      ';',
    ),

    suffix_declaration: $ => seq(
      'suffix',
      field('name', $.identifier),
      optional($.alias),
      repeat(seq(optional(','), choice(
        'IN', 'OUT', 'INOUT', 'LOCAL',
        'integer', 'binary', 'symbolic',
        prec.left(PREC.compare, seq(choice('>=', '<=', ':='), $._expression)),
      ))),
      ';',
    ),

    function_declaration: $ => seq(
      'function',
      field('name', $.identifier),
      optional($.alias),
      optional(seq('(', commaSep(choice($._expression, $.indexed_item, '...')), ')')),
      repeat(choice('symbolic', 'random')),
      optional(seq(
        'pipe', repeat($.string),
        optional(seq('format', $.string)),
      )),
      ';',
    ),

    environ_declaration: $ => seq(
      'environ',
      optional($.indexing),
      field('name', $.identifier),
      optional($.indexing),
      optional(seq(':=', $._expression)),
      ';',
    ),

    // ------------------------------------------------------------------
    // Data-mode statements (AMPL A.12, MathProg chapter 5)
    // ------------------------------------------------------------------

    _data_statement: $ => choice(
      $.set_data,
      $.param_data,
      $.var_data,
      $.default_symbol_statement,
    ),

    data_name: $ => $.identifier,

    // set name [subscripts] [:=] records ;
    set_data: $ => seq(
      'set',
      $.data_name,
      optional($.data_template),
      repeat($._set_data_item),
      ';',
    ),

    _set_data_item: $ => choice(
      $._data_value,
      $.data_tuple,
      $.data_transpose,
      $.data_include,
      alias(':=', $.data_assign),
      alias('default', $.symbol),
      ':',
      ',',
    ),

    // param name [default v] [:=] records ;
    // param [default v] : [set :] p1 p2 ... := rows ;
    param_data: $ => seq('param', $._param_data_body, ';'),

    var_data: $ => seq('var', $._param_data_body, ';'),

    _param_data_body: $ => choice(
      seq(
        $.data_name,
        optional($.data_default),
        repeat($._param_data_item),
      ),
      seq(
        optional($.data_default),
        ':',
        repeat($._param_data_item),
      ),
    ),

    data_default: $ => seq('default', $._data_value),

    _param_data_item: $ => choice(
      $._data_value,
      $.data_template,
      $.data_transpose,
      $.data_include,
      alias(':=', $.data_assign),
      ':',
      ',',
    ),

    // slice / template  [*, j, *]   and set subscripts  S[a, 2]
    data_template: $ => seq(
      '[', commaSep1(choice($._data_value, $.data_wildcard, ':')), ']',
    ),

    data_tuple: $ => seq(
      '(', commaSep1(choice($._data_value, $.data_wildcard, ':')), ')',
    ),

    data_wildcard: _ => '*',

    data_transpose: _ => token(seq('(', 'tr', ')')),

    data_include: $ => seq('include', $._file),

    _data_value: $ => choice(
      $.number,
      alias($._signed_numeral, $.number),
      alias($.identifier, $.symbol),
      alias($._data_symbol, $.symbol),
      $.string,
      $.data_missing,
      $.data_sign,
    ),

    data_missing: _ => '.',

    data_sign: _ => choice('+', '-'),

    // defaultsym sym ;   nodefaultsym ;
    default_symbol_statement: $ => seq(
      choice('defaultsym', 'nodefaultsym'),
      optional($._data_value),
      ';',
    ),

    // ------------------------------------------------------------------
    // Commands (AMPL A.14 - A.22, MathProg 4.6 - 4.10)
    // ------------------------------------------------------------------

    _command: $ => choice(
      $.data_command,
      $.model_command,
      $.include_command,
      $.solve_command,
      $.display_command,
      $.printf_command,
      $.let_command,
      $.entity_command,
      $.option_command,
      $.for_statement,
      $.repeat_statement,
      $.if_statement,
      $.reset_command,
      $.update_command,
      $.end_command,
      $.flow_command,
      $.file_command,
      $.cd_command,
      $.table_command,
      $.read_command,
      $.redeclare_command,
    ),

    data_command: $ => seq('data', optional($._file), ';'),

    model_command: $ => seq('model', optional($._file), ';'),

    include_command: $ => prec.right(seq(
      choice('include', 'commands'), $._file, optional(';'),
    )),

    _file: $ => choice($.string, $.filename, $.parenthesized_expression),

    solve_command: $ => seq(
      'solve',
      optional($.identifier),
      optional($.redirection),
      ';',
    ),

    // display / print [indexing:] items [redirection] ;
    display_command: $ => seq(
      choice('display', 'print', '_display', 'csvdisplay'),
      optional(choice(
        seq($.indexing, ':', $._output_list),
        seq(optional(':'), $._output_list),
      )),
      ';',
    ),

    printf_command: $ => seq(
      'printf',
      choice(
        seq($.indexing, ':', $._output_list),
        seq(optional(':'), $._output_list),
      ),
      ';',
    ),

    // Argument lists are right-recursive with the redirection at the tail,
    // so that no reduction is needed between the last argument and `>`.
    _output_list: $ => choice(
      seq(choice($._expression, $.indexed_item), optional($.output_redirection)),
      seq(choice($._expression, $.indexed_item), ',', $._output_list),
    ),

    _input_list: $ => choice(
      seq(choice($._expression, $.indexed_item), optional($.input_redirection)),
      seq(choice($._expression, $.indexed_item), ',', $._input_list),
    ),

    // `{i in S} x[i]` and `{i in S} (x[i], y[i])` inside argument lists
    indexed_item: $ => prec.right(seq($.indexing, $._expression)),

    // Redirection after an argument list. `> "file"`, `> (expr)` and
    // `> name` read as a comparison of the last argument; an unquoted file
    // name such as `out/sol.txt` is lexed as one `path` token.
    output_redirection: $ => choice(
      seq('>', $.path),
      seq('>>', choice($._expression, $.path)),
    ),

    input_redirection: $ => seq('<', $.path),

    // Redirection where no expression can precede it.
    redirection: $ => seq(
      choice('>', '>>', '<'),
      choice($._expression, $.path),
    ),

    let_command: $ => seq(
      'let',
      optional($.indexing),
      $._lvalue,
      ':=',
      $._expression,
      ';',
    ),

    _lvalue: $ => choice($._name, $.subscript_expression, $.suffix_expression),

    // fix / unfix / drop / restore / objective / delete / purge / expand ...
    entity_command: $ => seq(
      choice('fix', 'unfix', 'drop', 'restore', 'objective', 'delete',
        'purge', 'expand', 'solexpand', 'show', 'xref'),
      optional(seq(
        commaSep1(choice(
          seq(optional($.indexing), $._lvalue),
          seq('check', $.number),
        )),
        optional(seq(':=', $._expression)),
      )),
      optional($.redirection),
      ';',
    ),

    // option name [value ...] [, name [value ...]] ... ;
    option_command: $ => seq(
      choice('option', 'options'),
      commaSep(seq($.option_name, repeat($._option_value))),
      optional($.redirection),
      ';',
    ),

    option_name: $ => choice(
      seq($.identifier, optional(seq('.', $.identifier))),
      /[A-Za-z_]*\*[A-Za-z0-9_*]*/,
    ),

    _option_value: $ => choice(
      $.string,
      $.identifier,
      $.signed_number,
      $.option_reference,
      $.parenthesized_expression,
      $.path,
    ),

    signed_number: $ => seq(optional(choice('+', '-')), $.number),

    option_reference: _ => /\$\$?[A-Za-z_][A-Za-z0-9_]*/,

    block: $ => seq('{', repeat($._statement), '}'),

    for_statement: $ => seq(
      'for',
      optional(field('name', $.identifier)),
      $.indexing,
      optional(':'),
      $._statement,
    ),

    loop_condition: $ => seq(choice('while', 'until'), $._expression),

    repeat_statement: $ => prec.right(seq(
      'repeat',
      optional(field('name', $.identifier)),
      optional($.loop_condition),
      $.block,
      optional($.loop_condition),
      optional(';'),
    )),

    if_statement: $ => prec.right(seq(
      'if',
      field('condition', $._expression),
      'then',
      $._statement,
      optional(seq('else', $._statement)),
    )),

    reset_command: $ => seq(
      'reset',
      optional(choice(
        seq('data', commaSep($.identifier)),
        'options',
        seq('problem', commaSep($._lvalue)),
        seq('function', optional($.identifier)),
        'suffix',
      )),
      ';',
    ),

    update_command: $ => seq('update', 'data', commaSep($.identifier), ';'),

    end_command: _ => prec.right(seq('end', optional(';'))),

    flow_command: $ => seq(
      choice('break', 'continue', 'quit', 'exit'),
      optional(choice($._expression, 'all')),
      ';',
    ),

    // close / remove / shell / load / unload / reload / call / write /
    // solution, with a list of file names or expressions
    file_command: $ => seq(
      choice('close', 'remove', 'shell', 'load', 'unload', 'reload', 'call',
        'write', 'solution'),
      commaSep(choice($._expression, $.path)),
      optional($.redirection),
      ';',
    ),

    cd_command: $ => seq('cd', optional($._file), ';'),

    table_command: $ => seq(
      choice('read', 'write'), 'table', $._lvalue, ';',
    ),

    read_command: $ => seq(
      'read',
      choice(
        seq($.indexing, ':', $._input_list),
        $._input_list,
      ),
      ';',
    ),

    redeclare_command: $ => seq('redeclare', $._declaration),

    // ------------------------------------------------------------------
    // Expressions (AMPL A.3, A.4, A.6; MathProg chapter 3)
    // ------------------------------------------------------------------

    _expression: $ => choice(
      $.number,
      $.string,
      $._name,
      $.option_reference,
      $.subscript_expression,
      $.suffix_expression,
      $.function_call,
      $.parenthesized_expression,
      $.tuple,
      $.indexing,
      $.interval,
      $.unary_expression,
      $.binary_expression,
      $.range_expression,
      $.if_expression,
      $.implication_else,
      $.iterated_expression,
      $.piecewise_linear,
    ),

    _name: $ => choice(
      $.identifier,
      alias(choice(...SOFT_OPERATORS), $.identifier),
    ),

    // `{i in S, (j,k) in T: cond}`; also the set literal `{1, 2, "a"}` and
    // the special form `{if cond}`. A dummy binding `i in S` is a
    // membership expression.
    indexing: $ => choice(
      seq(
        '{',
        commaSep($._expression),
        optional(seq(':', field('condition', $._expression))),
        '}',
      ),
      seq('{', 'if', field('condition', $._expression), '}'),
    ),

    subscript_expression: $ => prec(PREC.postfix, seq(
      field('name', $._name),
      '[',
      commaSep1($._expression),
      ']',
    )),

    suffix_expression: $ => prec(PREC.postfix, seq(
      choice($._name, $.subscript_expression),
      '.',
      field('suffix', $.identifier),
    )),

    function_call: $ => prec(PREC.postfix, seq(
      field('name', choice($._name, 'min', 'max')),
      '(',
      commaSep(choice($._expression, $.indexed_item)),
      ')',
    )),

    parenthesized_expression: $ => seq(
      '(', choice($._expression, $.indexed_item), ')',
    ),

    tuple: $ => seq('(', $._expression, repeat1(seq(',', $._expression)), ')'),

    // interval [a, b]   integer (a, b]   [a, b)   (A.6.3)
    interval: $ => choice(
      seq(
        choice('interval', 'integer'),
        choice('[', '('), $._expression, ',', $._expression, choice(']', ')'),
      ),
      seq('[', $._expression, ',', $._expression, choice(']', ')')),
      seq('(', $._expression, ',', $._expression, ']'),
    ),

    unary_expression: $ => choice(
      prec(PREC.unary, seq(choice('+', '-'), $._expression)),
      prec(PREC.not, seq(choice('not', '!'), $._expression)),
      prec(PREC.unary, seq('card', $._expression)),
      // numberof k in ({i in S} x[i])
      prec.left(PREC.compare, seq('numberof', $._expression)),
    ),

    binary_expression: $ => {
      const table = [
        [PREC.complements, 'left', ['complements']],
        [PREC.implies, 'right', ['==>', '<==', '<==>']],
        [PREC.or, 'left', ['or', '||']],
        [PREC.and, 'left', ['and', '&&']],
        [PREC.compare, 'left', RELOP],
        [PREC.in, 'left', ['in', seq('not', 'in'), seq('!', 'in')]],
        [PREC.within, 'left',
          ['within', seq('not', 'within'), seq('!', 'within')]],
        [PREC.union, 'left', ['union', 'diff', 'symdiff']],
        [PREC.inter, 'left', ['inter']],
        [PREC.cross, 'left', ['cross']],
        [PREC.concat, 'left', ['&']],
        [PREC.additive, 'left', ['+', '-', 'less']],
        [PREC.multiplicative, 'left', ['*', '/', 'div', 'mod']],
        [PREC.power, 'right', ['^', '**']],
      ];
      return choice(...table.map(([p, assoc, ops]) =>
        prec[assoc](p, seq(
          field('left', $._expression),
          field('operator', ops.length > 1 ? choice(...ops) : ops[0]),
          field('right', $._expression),
        ))));
    },

    // `a .. b` and `a .. b by c`
    range_expression: $ => prec.left(PREC.range, seq(
      $._expression,
      choice('..', 'by'),
      $._expression,
    )),

    // logical constraint  `a ==> b else c`
    implication_else: $ => prec.right(PREC.implies, seq(
      $._expression, '==>', $._expression, 'else', $._expression,
    )),

    if_expression: $ => prec.right(PREC.conditional, seq(
      'if',
      field('condition', $._expression),
      'then',
      $._expression,
      optional(seq('else', $._expression)),
    )),

    // sum / prod / min / max / exists / forall / setof / union / inter,
    // and the counting operators count / alldiff / atmost / atleast / exactly
    iterated_expression: $ => choice(
      prec.right(PREC.iterated, seq(
        field('operator', choice('sum', 'prod', 'product', 'min', 'max',
          'count', 'alldiff')),
        $.indexing, $._expression)),
      prec.right(PREC.iterated, seq(
        field('operator', choice('atmost', 'atleast', 'exactly')),
        $._expression, $.indexing, $._expression)),
      prec.right(PREC.quantifier, seq(
        field('operator', choice('exists', 'forall')),
        $.indexing, $._expression)),
      prec.right(PREC.range, seq(
        field('operator', 'setof'),
        $.indexing, $._expression)),
      prec.right(PREC.union, seq(
        field('operator', choice('union', 'inter')),
        $.indexing, $._expression)),
    ),

    // <<breakpoints; slopes>> var      (AMPL A.4.3)
    piecewise_linear: $ => prec(PREC.unary, seq(
      '<<',
      commaSep1(choice($._expression, $.indexed_item)),
      ';',
      commaSep1(choice($._expression, $.indexed_item)),
      '>>',
      $._expression,
    )),
  },
});
