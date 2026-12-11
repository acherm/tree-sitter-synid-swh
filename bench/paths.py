"""Where things are.

In order: an environment variable, then `paths.local.json` at the root of the repository (not
committed: {"SYNID_BENCH": "/path/…", …}), then a default.

SYNID_BENCH        a checkout of synid-bench (the benchmarks, Synid's and Jev's stored answers);
                   default: a sibling of this repository
PL_ULTIMATE_LLM    a checkout of PL-ultimate-llm (taxonomy, extension claims, Software Heritage
                   counts); default: a sibling of this repository
TS_EXPERIMENT_WORK where parses, built grammars and the registry go; default: the repository
TS_PACK_CACHE      tree-sitter-language-pack's directory of compiled grammars
TS_CLASSIFIER_BIN  the ts_indexer binary; default: ts_classifier/target/release/ts_indexer
"""
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
_local = json.loads((ROOT / "paths.local.json").read_text()) if (ROOT / "paths.local.json").exists() else {}


def _get(name, default):
    return Path(os.environ.get(name) or _local.get(name) or default)


WORK = _get("TS_EXPERIMENT_WORK", ROOT)
SYNID_BENCH = _get("SYNID_BENCH", ROOT.parent / "synid-bench")
PL_ULTIMATE_LLM = _get("PL_ULTIMATE_LLM", ROOT.parent / "PL-ultimate-llm")
PACK_CACHE = _get("TS_PACK_CACHE", Path.home() / "Library" / "Caches" / "tree-sitter-language-pack" / "v2.1.0" / "libs")
BIN = _get("TS_CLASSIFIER_BIN", ROOT / "ts_classifier" / "target" / "release" / "ts_indexer")
RESULTS = ROOT / "results"  # the shared snapshot

_SIZES = None


def size_of(file, case_id):
    """bytes of a benchmark file; when the file is not there, the size recorded with the packed parses
    (out/sizes.json, written by `ts_parses.py unpack`)"""
    global _SIZES
    if file.exists():
        return file.stat().st_size
    if _SIZES is None:
        p = WORK / "out" / "sizes.json"
        _SIZES = json.loads(p.read_text()) if p.exists() else {}
    return _SIZES.get(case_id, 0)
