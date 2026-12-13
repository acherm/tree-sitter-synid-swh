# Sanity suite

45 small files whose language is beyond doubt, one directory per case (`files/<case>/<file name>`),
listed in `cases.csv` with the expected language, the other answers that count as right, and the
grammar of the pack that must parse the file. All were written for this suite.

```bash
python bench/ts_sanity.py grammars                      # the pack's grammars (runs anywhere; in CI on every push)
SYNID=/path/to/synid python bench/ts_sanity.py synid    # Synid names the expected language
python bench/ts_sanity.py check                         # ts_classifier's check settles on it
python bench/ts_sanity.py all [--record]
```

Exit status 1 on a regression: a case that fails and that `baselines/<target>.json` does not list as
failing. `--record` rewrites the baseline. Known failures of `check` today: `md` (the Markdown grammar
accepts anything, so a parse is no evidence) and `sql` (plain SQL also parses as its dialects).

What it caught when it was written (December 2026):

| target | passes | |
|---|---:|---|
| Synid 9bc1c32 (June) | 31 of 45 | `.js` answered GDScript or Python, `.css` Assembly, `.html` XML, `.json` Text |
| Synid 48c3c45 (October, the benchmark's baseline) | — | the same small files answered `Text` |
| Synid d433099 (December) | 45 of 45 | |
| ts_classifier's check, before | 26 of 45 | "several parse" whenever two candidate languages share a grammar (Ruby and Mirah); `Makefile` and `Dockerfile` had no candidate |
| ts_classifier's check, after | 43 of 45 | |

Add a case when a real file is found that a tool gets wrong although its language is not in doubt.
