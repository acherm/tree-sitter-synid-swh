#!/usr/bin/env python3
"""Harvest grammars that are not in the pack from go-sitter-forest's catalogue
(harvest/grammars.json: language, url, pinned revision): fetch each at its revision into
harvest/src/<language>, build those whose generated parser (src/parser.c) is committed into
extra/<symbol>@forest.dylib. No `tree-sitter generate`: a grammar.js is never executed here.
Writes harvest/status.json."""
import glob, json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

import paths

HERE = str(paths.WORK)
H = os.path.join(HERE, "harvest")
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())


def sh(cmd, cwd=None, timeout=600):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def one(e):
    lang, dst = e["language"], os.path.join(H, "src", e["language"])
    r = {"language": lang, "url": e.get("url"), "revision": e.get("revision")}
    if not e.get("url"):
        return {**r, "status": "no url"}
    e = {**e, "revision": e.get("revision") or e.get("reference") or "HEAD"}
    try:
        if not os.path.isdir(os.path.join(dst, ".git")):
            os.makedirs(dst, exist_ok=True)
            sh(["git", "init", "-q"], dst)
            p = sh(["git", "fetch", "-q", "--depth", "1", e["url"], e["revision"]], dst)
            if p.returncode:
                p = sh(["git", "fetch", "-q", "--depth", "1", e["url"], e.get("reference", "HEAD")], dst)
            if p.returncode:
                return {**r, "status": "fetch failed", "detail": p.stderr.strip()[-200:]}
            sh(["git", "checkout", "-q", "FETCH_HEAD"], dst)
        parsers = [p for p in glob.glob(os.path.join(dst, "**", "src", "parser.c"), recursive=True)
                   if "node_modules" not in p]
        if not parsers:
            return {**r, "status": "no committed parser"}
        built = []
        for pc in sorted(parsers, key=len):
            m = re.search(r"TSLanguage \*tree_sitter_(\w+)\(", open(pc, errors="replace").read())
            if not m:
                continue
            sym, gdir = m.group(1), os.path.dirname(os.path.dirname(pc))
            out = os.path.join(HERE, "extra", f"{sym}@forest.dylib")
            if norm(sym) in KNOWN or os.path.exists(out):
                continue
            p = sh(["tree-sitter", "build", "-o", out, gdir])
            if p.returncode == 0 and os.path.exists(out):
                built.append(sym)
            else:
                r["detail"] = (p.stderr.strip().splitlines() or [""])[-1][:200]
        return {**r, "status": "built" if built else "build failed" if "detail" in r else "already known",
                "symbols": built}
    except Exception as ex:
        return {**r, "status": "error", "detail": repr(ex)[:200]}


if __name__ == "__main__":
    import tree_sitter_language_pack as pack
    KNOWN = {norm(g) for g in pack.manifest_languages()} | \
            {norm(f.split("@")[0].replace(".dylib", "")) for f in os.listdir(os.path.join(HERE, "extra"))}
    cat = json.load(open(os.path.join(H, "grammars.json")))
    todo = [e for e in cat if norm(e["language"]) not in KNOWN]
    print(f"{len(cat)} in the catalogue, {len(todo)} not in the pack by name", flush=True)
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, todo))
    json.dump(res, open(os.path.join(H, "status.json"), "w"), indent=1)
    import collections
    print(collections.Counter(r["status"] for r in res))
    print(sum(len(r.get("symbols", [])) for r in res), "grammars built")
