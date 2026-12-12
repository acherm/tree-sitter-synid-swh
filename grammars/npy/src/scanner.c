// The binary parts of an NPY file: the magic string, the version, the header's length, the data.
#include "tree_sitter/parser.h"
#include <stdlib.h>

enum TokenType { MAGIC, VERSION, HEADER_LENGTH, DATA };

typedef struct { uint8_t major; } Scanner;

void *tree_sitter_npy_external_scanner_create(void) {
  Scanner *s = (Scanner *)calloc(1, sizeof(Scanner));
  return s;
}
void tree_sitter_npy_external_scanner_destroy(void *p) { free(p); }
unsigned tree_sitter_npy_external_scanner_serialize(void *p, char *buffer) {
  buffer[0] = (char)((Scanner *)p)->major;
  return 1;
}
void tree_sitter_npy_external_scanner_deserialize(void *p, const char *buffer, unsigned length) {
  ((Scanner *)p)->major = length ? (uint8_t)buffer[0] : 0;
}

bool tree_sitter_npy_external_scanner_scan(void *p, TSLexer *lexer, const bool *valid) {
  Scanner *s = (Scanner *)p;
  if (valid[MAGIC] && valid[VERSION]) return false;  // error recovery: nothing to offer

  if (valid[MAGIC]) {
    // 0x93 is not valid UTF-8 on its own: the lexer hands it over as an invalid character
    if (lexer->lookahead >= 0 && lexer->lookahead < 0x80) return false;
    lexer->advance(lexer, false);
    for (const char *c = "NUMPY"; *c; c++) {
      if (lexer->lookahead != *c) return false;
      lexer->advance(lexer, false);
    }
    lexer->result_symbol = MAGIC;
    return true;
  }
  if (valid[VERSION]) {
    if (lexer->lookahead < 1 || lexer->lookahead > 3) return false;
    s->major = (uint8_t)lexer->lookahead;
    lexer->advance(lexer, false);
    if (lexer->lookahead != 0 || lexer->eof(lexer)) return false;  // minor version: 0
    lexer->advance(lexer, false);
    lexer->result_symbol = VERSION;
    return true;
  }
  if (valid[HEADER_LENGTH]) {
    // 2 or 4 bytes; a byte above 0x7f may be decoded with its neighbour, so stop at the header's brace
    int n = s->major == 1 ? 2 : 4, read = 0;
    while (read < n && lexer->lookahead != '{' && !lexer->eof(lexer)) {
      lexer->advance(lexer, false);
      read++;
    }
    if (read == 0 || lexer->lookahead != '{') return false;
    lexer->result_symbol = HEADER_LENGTH;
    return true;
  }
  if (valid[DATA]) {
    bool any = false;
    while (!lexer->eof(lexer)) {
      lexer->advance(lexer, false);
      any = true;
    }
    lexer->result_symbol = DATA;
    return any;
  }
  return false;
}
