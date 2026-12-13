# Sanity suite

*45 small files whose language is beyond doubt (`tests/sanity/`), by `bench/ts_sanity.py`. A failure that the recorded baseline did not have is a regression.*

## grammars: 45 of 45 pass

tree-sitter-language-pack 2.1.0.

## synid: 45 of 45 pass

Synid d433099 (2026-12-11), default configuration.

## check: 43 of 45 pass

ts_classifier check, with the registry and the mapping of this repository.

| case | file | expected | got | |
|---|---|---|---|---|
| md | `README.md` | Markdown | check: none parses | known |
| sql | `schema.sql` | SQL | check: several parse | known |

