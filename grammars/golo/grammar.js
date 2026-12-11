/**
 * Tree-sitter grammar for the Golo programming language (eclipse golo-lang).
 *
 * Written from the official JavaCC/JJTree grammar
 * (src/main/jjtree/org/eclipse/golo/compiler/parser/Golo.jjt).
 * Rule names follow the productions of that file where practical.
 *
 * Deliberate simplification: Golo's lexer emits NEWLINE tokens and the parser
 * allows "BlankLine" (newline or comment) at a fixed set of places. Statements
 * need no separator at all, so here newlines and comments are plain extras.
 */

/// <reference types="tree-sitter-cli/dsl" />
// @ts-check

// Golo identifiers: <LETTER> (<LETTER> | [0-9])*. LETTER is a generated table of
// "$", "_", letters, letter-numbers and a large set of currency/math/other
// symbols; approximated here with Unicode classes (ASCII part is exact).
const ID_START = 'a-zA-Z_$\\p{L}\\p{Nl}\\p{Sc}\\p{So}\\u00AC\\u00B1\\u2190-\\u23FF\\u2500-\\u27BF';
const ID = `[${ID_START}][${ID_START}0-9]*`;
const QUALIFIED = `${ID}(\\.${ID})*`;
const DIGITS = '[0-9](_?[0-9])*';
const ESCAPE = '\\\\[ntbrf\\\\"\']|\\\\u+[0-9a-fA-F]{4}';
const EOL = '(\\r?\\n|\\r)';

const PREC = {
  WITH: 1,
  CLOSURE: 2,
  OR_IFNULL: 3,
  OR: 4,
  AND: 5,
  EQUALITY: 6,
  RELATIONAL: 7,
  ADDITIVE: 8,
  MULTIPLICATIVE: 9,
  UNARY: 10,
  INVOCATION: 11,
  CALL: 12,
};

const commaSep1 = rule => seq(rule, repeat(seq(',', rule)));
const commaSep = rule => optional(commaSep1(rule));

module.exports = grammar({
  name: 'golo',

  word: $ => $.identifier,

  extras: $ => [/[ \t\r\f\n﻿]/, $.comment],

  conflicts: $ => [
    // "&a { &b }": the braces hold either statements or top-level declarations
    [$.macro_invocation, $._toplevel_macro_invocation],
  ],

  supertypes: $ => [$._statement, $._expression, $._literal],

  rules: {
    // CompilationUnit
    source_file: $ => seq(
      $.module_declaration,
      repeat($.import_declaration),
      repeat(choice($._toplevel_declaration, $.let_or_var)),
    ),

    module_declaration: $ => seq(
      optional($.documentation),
      repeat($.decorator),
      'module',
      field('name', $.qualified_name),
    ),

    import_declaration: $ => seq(
      'import',
      optional(field('relative', '.')),
      field('name', $.qualified_name),
      optional($.multi_import),
    ),

    // ".{" is a single token in Golo
    multi_import: $ => seq('.{', $.qualified_name, repeat1(seq(',', $.qualified_name)), '}'),

    _toplevel_declaration: $ => choice(
      $.function_declaration,
      $.struct_declaration,
      $.union_declaration,
      $.augment_declaration,
      $.named_augmentation_declaration,
      alias($._toplevel_macro_invocation, $.macro_invocation),
    ),

    _declaration_prefix: $ => choice(
      seq($.documentation, repeat($.decorator)),
      repeat1($.decorator),
    ),

    function_declaration: $ => seq(
      optional($._declaration_prefix),
      optional('local'),
      $._function_definition,
    ),

    _function_definition: $ => seq(
      choice('function', 'macro'),
      field('name', $.identifier),
      '=',
      field('body', $.function),
    ),

    // function inside an augmentation: no "local"
    _augmentation_function: $ => seq(
      optional($._declaration_prefix),
      $._function_definition,
    ),

    decorator: $ => seq(
      '@',
      optional('!'),
      $._invocation_expression,
    ),

    struct_declaration: $ => seq(
      optional($._declaration_prefix),
      'struct',
      field('name', $.identifier),
      '=',
      $._members,
    ),

    _members: $ => seq('{', commaSep1($.member_declaration), '}'),

    member_declaration: $ => seq(optional($.documentation), field('name', $.identifier)),

    union_declaration: $ => seq(
      optional($._declaration_prefix),
      'union',
      field('name', $.identifier),
      '=',
      '{',
      repeat($.union_value),
      '}',
    ),

    union_value: $ => seq(
      optional($._declaration_prefix),
      field('name', $.identifier),
      optional(seq('=', $._members)),
    ),

    augment_declaration: $ => seq(
      optional($._declaration_prefix),
      choice('augment', 'pimp'),
      field('target', $.qualified_name),
      choice(
        $.augmentation_body,
        seq('with', commaSep1($.qualified_name)),
      ),
    ),

    named_augmentation_declaration: $ => seq(
      optional($._declaration_prefix),
      'augmentation',
      field('name', $.identifier),
      '=',
      $.augmentation_body,
    ),

    augmentation_body: $ => seq(
      '{',
      repeat(choice(
        alias($._augmentation_function, $.function_declaration),
        alias($._toplevel_macro_invocation, $.macro_invocation),
      )),
      '}',
    ),

    // ---------------------------------------------------------------- macros

    // MacroInvocation: "&" QualifiedName (Arguments)? ( "{" (Import | Toplevel)+ "}" | Block )?
    macro_invocation: $ => prec.right(seq(
      '&',
      field('name', $.qualified_name),
      optional($.arguments),
      optional(choice($.block, $.macro_declarations)),
    )),

    _toplevel_macro_invocation: $ => prec.dynamic(1, prec.right(seq(
      '&',
      field('name', $.qualified_name),
      optional($.arguments),
      optional(choice($.block, $.macro_declarations)),
    ))),

    macro_declarations: $ => seq(
      '{',
      repeat1(choice($.import_declaration, $._toplevel_declaration)),
      '}',
    ),

    // ------------------------------------------------------------ statements

    block: $ => seq('{', repeat($._statement), '}'),

    _statement: $ => choice(
      $.assignment,
      $.destructuring_assignment,
      $.let_or_var,
      $.expression_statement,
      $.return_statement,
      $.if_statement,
      $.while_statement,
      $.for_statement,
      $.foreach_statement,
      $.throw_statement,
      $.try_statement,
      $.case_statement,
      $.continue_statement,
      $.break_statement,
    ),

    expression_statement: $ => $._expression,

    let_or_var: $ => seq(
      choice('let', 'var'),
      field('name', $.identifier),
      '=',
      field('value', $._expression),
    ),

    assignment: $ => seq(
      field('name', $.identifier),
      '=',
      field('value', $._expression),
    ),

    destructuring_assignment: $ => seq(
      optional(choice('let', 'var')),
      $.destructured_names,
      '=',
      field('value', $._expression),
    ),

    destructured_names: $ => seq(
      $.identifier,
      repeat1(seq(',', $.identifier)),
      optional('...'),
    ),

    return_statement: $ => prec.right(seq('return', optional($._expression))),

    continue_statement: _ => 'continue',

    break_statement: _ => 'break',

    throw_statement: $ => seq('throw', $._expression),

    if_statement: $ => seq(
      'if',
      field('condition', $._expression),
      field('consequence', $.block),
      optional(seq('else', field('alternative', choice($.if_statement, $.block)))),
    ),

    while_statement: $ => seq(
      'while',
      field('condition', $._expression),
      field('body', $.block),
    ),

    for_statement: $ => prec.right(seq(
      'for',
      '(',
      field('initializer', $.let_or_var),
      ',',
      field('condition', $._expression),
      ',',
      field('update', $._statement),
      ')',
      optional(field('body', $.block)),
    )),

    foreach_statement: $ => prec.right(seq(
      'foreach',
      choice($._foreach_header, seq('(', $._foreach_header, ')')),
      optional(field('body', $.block)),
    )),

    _foreach_header: $ => seq(
      choice(field('element', $.identifier), $.destructured_names),
      'in',
      field('iterable', $._expression),
      optional(seq('when', field('guard', $._expression))),
    ),

    try_statement: $ => seq(
      'try',
      field('body', $.block),
      choice(
        $.finally_clause,
        seq($.catch_clause, optional($.finally_clause)),
      ),
    ),

    catch_clause: $ => seq('catch', '(', field('exception', $.identifier), ')', $.block),

    finally_clause: $ => seq('finally', $.block),

    case_statement: $ => seq(
      'case',
      '{',
      repeat1($.case_when_clause),
      $.case_otherwise_clause,
      '}',
    ),

    case_when_clause: $ => seq('when', field('condition', $._expression), $.block),

    case_otherwise_clause: $ => seq('otherwise', $.block),

    // ----------------------------------------------------------- expressions

    // ExpressionStatement: OrIfNullExpression (LocalDeclaration)?
    _expression: $ => choice($._operator_expression, $.local_declaration_expression),

    local_declaration_expression: $ => prec(PREC.WITH, seq(
      $._operator_expression,
      'with',
      '{',
      repeat1(choice($.assignment, $.destructuring_assignment)),
      '}',
    )),

    _operator_expression: $ => choice(
      $.binary_expression,
      $.unary_expression,
      $._invocation_expression,
    ),

    binary_expression: $ => {
      const table = [
        [PREC.OR_IFNULL, 'orIfNull'],
        [PREC.OR, 'or'],
        [PREC.AND, 'and'],
        [PREC.EQUALITY, choice('==', '!=', 'is', 'isnt')],
        [PREC.RELATIONAL, choice('<', '<=', '>', '>=', 'oftype')],
        [PREC.ADDITIVE, choice('+', '-')],
        [PREC.MULTIPLICATIVE, choice('*', '/', '%')],
      ];
      return choice(...table.map(([p, op]) => prec.left(p, seq(
        field('left', $._operator_expression),
        field('operator', op),
        field('right', $._operator_expression),
      ))));
    },

    unary_expression: $ => prec(PREC.UNARY, seq('not', $._invocation_expression)),

    // InvocationExpression: Atom ((":" | "?:") MethodInvocation)* (AnonymousFunctionInvocation)*
    _invocation_expression: $ => choice(
      $._atom,
      $.method_invocation,
      $.anonymous_function_invocation,
    ),

    method_invocation: $ => prec.left(PREC.INVOCATION, seq(
      field('receiver', $._invocation_expression),
      field('operator', choice(':', '?:')),
      field('name', $.identifier),
      $.arguments,
    )),

    anonymous_function_invocation: $ => prec.left(PREC.INVOCATION, seq(
      field('function', $._invocation_expression),
      optional('!'),
      $.arguments,
    )),

    _atom: $ => choice(
      $.function_invocation,
      $.reference,
      $.macro_invocation,
      $.match_expression,
      $._literal,
      $.function,
      $.collection_literal,
      $.parenthesized_expression,
    ),

    reference: $ => $.identifier,

    function_invocation: $ => prec(PREC.CALL, seq(
      field('name', choice($.identifier, alias($._dotted_name, $.qualified_name))),
      optional('!'),
      $.arguments,
    )),

    arguments: $ => seq('(', commaSep($._argument), ')'),

    _argument: $ => choice($.named_argument, $._expression),

    named_argument: $ => seq(field('name', $.identifier), '=', field('value', $._expression)),

    parenthesized_expression: $ => seq('(', $._expression, ')'),

    // Function: ("|" Parameters ("...")? "|")? (Block | "->" ExpressionStatement)
    function: $ => prec.right(PREC.CLOSURE, seq(
      optional($.parameters),
      choice(
        field('body', $.block),
        seq('->', field('body', $._expression)),
      ),
    )),

    parameters: $ => seq('|', commaSep1($.identifier), optional('...'), '|'),

    match_expression: $ => seq(
      'match',
      '{',
      repeat1($.match_when_clause),
      $.match_otherwise_clause,
      '}',
    ),

    match_when_clause: $ => seq(
      'when',
      field('condition', $._expression),
      'then',
      field('value', $._expression),
    ),

    match_otherwise_clause: $ => seq('otherwise', field('value', $._expression)),

    // CollectionLiteral: tuple, typed collections, ranges and comprehensions
    collection_literal: $ => seq(
      field('kind', choice('[', 'array[', 'list[', 'set[', 'map[', 'vector[', 'tuple[')),
      optional(seq(
        $._expression,
        optional(choice(
          repeat1(seq(',', $._expression)),
          seq('..', $._expression),
          repeat1(choice($.foreach_statement, $.for_statement)),
        )),
      )),
      ']',
    ),

    // -------------------------------------------------------------- literals

    _literal: $ => choice(
      $.class_literal,
      $.string,
      $.multiline_string,
      $.char,
      $.big_decimal,
      $.big_integer,
      $.float,
      $.double,
      $.long,
      $.integer,
      $.null,
      $.true,
      $.false,
      $.function_reference,
    ),

    // In Golo the sign belongs to the number token: ("-")? [0-9] ...
    integer: _ => seq(optional('-'), token(new RegExp(DIGITS))),
    long: _ => seq(optional('-'), token(new RegExp(`${DIGITS}_L`))),
    big_integer: _ => seq(optional('-'), token(new RegExp(`${DIGITS}_B`))),
    double: _ => seq(optional('-'), token(new RegExp(
      `${DIGITS}(\\.${DIGITS}(e-?[0-9]+)?|e-?[0-9]+)`))),
    float: _ => seq(optional('-'), token(new RegExp(
      `${DIGITS}(\\.${DIGITS})?(e-?[0-9]+)?_F`))),
    big_decimal: _ => seq(optional('-'), token(new RegExp(
      `${DIGITS}(\\.${DIGITS}(e-?[0-9]+)?|e-?[0-9]+)_B`))),

    string: _ => token(new RegExp(`"([^"\\\\\\n\\r]|${ESCAPE})*"`)),

    // """ ... """ ; inside, \" does not take part in a closing delimiter
    multiline_string: _ => token(new RegExp(
      '"""(("|"")?([^"\\\\]|\\\\+"|\\\\+[^"\\\\]))*"""')),

    char: _ => token(new RegExp(`'([^'\\\\\\n\\r]|${ESCAPE})'`)),

    null: _ => 'null',
    true: _ => 'true',
    false: _ => 'false',

    // java.util.List.class, some.Module.module (single token, no spaces)
    class_literal: _ => token(new RegExp(`${QUALIFIED}\\.(class|module)`)),

    // ^f, ^mod.ule::f, ^f\2, ^f\2...
    function_reference: _ => token(new RegExp(
      `\\^(${QUALIFIED}::)?${ID}(\\\\-?${DIGITS}(\\.\\.\\.)?)?`)),

    // ----------------------------------------------------------------- names

    qualified_name: $ => seq($.identifier, repeat(seq('.', $.identifier))),

    _dotted_name: $ => seq($.identifier, repeat1(seq('.', $.identifier))),

    // A leading backtick escapes a keyword: `is, `module ...
    identifier: _ => new RegExp('`?' + ID),

    // --------------------------------------------------------------- trivia

    comment: _ => token(/#[^\n\r]*/),

    // "----" EOL  anything  "----" EOL  (first closing line wins)
    documentation: _ => token(new RegExp(
      `----[ \\t]*${EOL}` +
      '(' +
        '[^-]' +
        '|(-|--|---)[^-]' +
        '|(-----*[ \\t]+)*-----*[ \\t]*[^ \\t\\r\\n-]' +
        '|(-----*[ \\t]+)+(-|--|---)[^-]' +
      ')*' +
      `(-----*[ \\t]+)*-----*[ \\t]*${EOL}`)),
  },
});
