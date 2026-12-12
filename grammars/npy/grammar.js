/**
 * The NPY file format of NumPy (a saved array): https://numpy.org/doc/stable/reference/generated/numpy.lib.format.html
 *
 *   \x93NUMPY            magic string (6 bytes)
 *   major minor          format version (2 bytes): 1.0, 2.0 or 3.0
 *   header length        little-endian, 2 bytes (version 1) or 4 bytes (versions 2 and 3)
 *   header               a Python dictionary literal — 'descr', 'fortran_order', 'shape' —
 *                        padded with spaces and ended by a newline
 *   data                 the array's bytes
 *
 * A binary format: the bytes before the header and the data after it are read by the external
 * scanner (src/scanner.c); the header, which is text, is parsed by the grammar. The point is not to
 * read the array but to say, with certainty, "this is an NPY file" — and to expose what its header
 * declares.
 */
const commaSep = rule => optional(seq(rule, repeat(seq(',', rule)), optional(',')));

module.exports = grammar({
  name: 'npy',
  externals: $ => [$.magic, $.version, $.header_length, $.data],
  extras: _ => [' '],
  rules: {
    file: $ => seq($.magic, $.version, $.header_length, $.header, '\n', optional($.data)),
    header: $ => $.dictionary,
    dictionary: $ => seq('{', commaSep($.pair), '}'),
    pair: $ => seq(field('key', $.string), ':', field('value', $._value)),
    _value: $ => choice($.string, $.boolean, $.none, $.integer, $.tuple, $.list, $.dictionary),
    tuple: $ => seq('(', commaSep($._value), ')'),
    list: $ => seq('[', commaSep($._value), ']'),
    string: _ => choice(/'[^'\n]*'/, /"[^"\n]*"/),
    boolean: _ => choice('True', 'False'),
    none: _ => 'None',
    integer: _ => /-?\d+L?/,
  },
});
