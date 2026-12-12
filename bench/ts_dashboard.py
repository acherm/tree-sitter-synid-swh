#!/usr/bin/env python3
"""A single-page dashboard of what tree-sitter covers: languages and file extensions that a grammar
supports well, partly, or not at all, ranked by the files at stake in Software Heritage.

    ts_dashboard.py [--record "<note>"]   → out/dashboard.html

Reads out/COVERAGE.csv, out/grammar_stats.json, out/mapping.json (falling back to the snapshot in
results/), results/harvested_grammars.txt and Software Heritage's files per extension
(PL-ultimate-llm). With --record, appends the day's totals to results/history.json, which the
page shows as its "Evolution" section: record after each change of grammars or of the benchmark.
The page is self-contained (data inline, no network)."""
import collections, csv, datetime, gzip, json, sys
import paths
from ts_analyze import OUT

# fine status → (group, label); groups: covered / partial / missing
STATUS = {
    "good": ("covered", "Confirms"),
    "candidates": ("covered", "Tells candidates apart"),
    "near": ("partial", "Near: small errors"),
    "weak": ("partial", "Weak grammar"),
    "broken": ("partial", "Hangs or crashes"),
    "permissive": ("partial", "Accepts anything"),
    "unmeasured": ("partial", "Not measured"),
    "borrowed": ("partial", "Via another grammar"),
    "repo": ("missing", "No grammar, repository exists"),
    "none": ("missing", "No grammar"),
}


def fine(status):
    s = status.split(":")[0].split(" (")[0]
    return {"good": "good", "good among candidates": "candidates", "near": "near", "weak": "weak",
            "broken": "broken", "permissive": "permissive", "grammar, not measured": "unmeasured",
            "parsed by another language's grammar": "borrowed",
            "no grammar; a repository exists": "repo", "no grammar": "none"}[s]


def src(name):
    p = OUT / name
    return p if p.exists() else paths.RESULTS / name


def main():
    rows = list(csv.DictReader(open(src("COVERAGE.csv"))))
    stats = json.load(open(src("grammar_stats.json")))
    mapping = json.load(open(src("mapping.json")))
    harvested = [l for l in open(paths.RESULTS / "harvested_grammars.txt").read().split() if l]

    langs = []
    for r in rows:
        f = fine(r["status"])
        status = r["status"]
        langs.append({
            "n": r["language"], "t": r["type"] or "", "l": r["in_linguist"] == "yes", "s": f,
            "x": r["primary_extensions"], "f": int(r["swh_files_share"]),
            "g": r["best_grammar"] or (status[status.index("(") + 1:-1] if f == "borrowed" else ""),
            "o": int(r["own_files"] or 0), "c": int(r["clean"] or 0), "w": int(r["within_1pct"] or 0),
            "fa": float(r["false_accept_rate"]) if r["false_accept_rate"] else None,
            "d": int(r["hang_or_crash"] or 0), "r": r["known_repository"],
        })

    best = {l: e["grammars"][0] for l, e in mapping["languages"].items()}
    exts_map = mapping["extensions"]
    pop, total = {}, 0
    with gzip.open(paths.PL_ULTIMATE_LLM / "data" / "derived" / "swh_extensions_popularity.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            n = int(r["total_occ"])
            if r["extension"] != "no extension":
                total += n
            if r["extension"] in exts_map:
                pop[r["extension"]] = n
    usable = ("good", "candidates", "near")
    exts = []
    for e, ls in exts_map.items():
        vs = [best[l]["verdict"] if l in best else "none" for l in ls]
        k = ("all" if all(v in usable for v in vs) else "some" if any(v in usable for v in vs)
             else "unusable" if any(v != "none" for v in vs) else "none")
        exts.append({"e": e, "f": pop.get(e, 0), "k": k, "c": [[l, v] for l, v in zip(ls, vs)]})
    exts.sort(key=lambda x: -x["f"])

    synthesized = {d.name for d in (paths.ROOT / "grammars").iterdir() if d.is_dir()}
    origin = collections.Counter("synthesized" if g.split("@")[0] in synthesized else "catalogue" if g.endswith("@forest")
                                 else "other repositories" if "@" in g else "pack" for g in stats)
    meta = {
        "date": datetime.date.today().isoformat(),
        "grammars": {"measured": len(stats), "catalogue": 0, **origin},
        "verdicts": collections.Counter(s["verdict"] for s in stats.values()),
        "swh_total": total, "swh_known": sum(pop.values()),
    }

    # history: totals of the default scope (Linguist's programming and markup languages)
    hist_path = paths.RESULTS / "history.json"
    history = json.loads(hist_path.read_text()) if hist_path.exists() else []
    if "--record" in sys.argv:
        scope = [l for l in langs if l["l"] and l["t"] in ("programming", "markup")]
        tot = sum(l["f"] for l in scope) or 1
        snap = {"date": meta["date"], "note": sys.argv[sys.argv.index("--record") + 1] if len(sys.argv) > sys.argv.index("--record") + 1 else "",
                "grammars": len(stats), "languages": len(scope)}
        for g in ("covered", "partial", "missing"):
            sel = [l for l in scope if STATUS[l["s"]][0] == g]
            snap[g] = len(sel)
            snap[g + "_files"] = round(100 * sum(l["f"] for l in sel) / tot, 1)
        history = [h for h in history if h["date"] != snap["date"]] + [snap]
        hist_path.write_text(json.dumps(history, indent=1) + "\n")

    data = {"meta": meta, "status": STATUS, "langs": langs, "exts": exts, "history": history}
    html = TEMPLATE.replace("__DATA__", json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/"))
    (OUT / "dashboard.html").write_text(html)
    print(f"{OUT / 'dashboard.html'}: {len(langs)} languages, {len(exts)} extensions, {len(html) // 1024} kB")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tree-sitter coverage of languages and file extensions</title>
<style>
:root {
  color-scheme: light;
  --surface-0: #f6f6f4; --surface-1: #ffffff; --surface-2: #f0f0ee; --line: #e2e2df;
  --text-primary: #191919; --text-secondary: #666666;
  --good: #0aac23; --warning: #fbb315; --critical: #dc3c3d; --neutral: #b9b9b6; --accent: #257de0;
}
@media (prefers-color-scheme: dark) {
  :root {
    color-scheme: dark;
    --surface-0: #121212; --surface-1: #191919; --surface-2: #242424; --line: #333333;
    --text-primary: #efefef; --text-secondary: #9c9c9c; --neutral: #5a5a5a; --accent: #338ced;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--surface-0); color: var(--text-primary);
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
main { max-width: 1180px; margin: 0 auto; padding: 24px 20px 60px; }
h1 { font-size: 22px; margin: 0 0 4px; text-wrap: balance; }
h2 { font-size: 16px; margin: 0 0 2px; }
.sub { color: var(--text-secondary); margin: 0 0 14px; max-width: 78ch; }
.card { background: var(--surface-1); border: 1px solid var(--line); border-radius: 8px; padding: 16px 18px; margin-top: 16px; }
.filters { display: flex; flex-wrap: wrap; gap: 10px 16px; align-items: center; margin-top: 16px; }
.filters label { color: var(--text-secondary); font-size: 13px; }
select, input[type=search], button { font: inherit; color: inherit; background: var(--surface-1);
  border: 1px solid var(--line); border-radius: 6px; padding: 5px 9px; }
button { cursor: pointer; } button[aria-pressed=true] { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-top: 16px; }
.tile { background: var(--surface-1); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; }
.tile .k { color: var(--text-secondary); font-size: 12.5px; }
.tile .v { font-size: 26px; font-weight: 650; font-variant-numeric: tabular-nums; line-height: 1.2; }
.tile .d { color: var(--text-secondary); font-size: 12.5px; }
.seg { display: flex; height: 26px; gap: 2px; margin: 8px 0 6px; }
.seg span { display: block; min-width: 2px; border-radius: 3px; }
.seg span:hover, .bar:hover i { filter: brightness(1.12); }
.seglabel { display: flex; justify-content: space-between; color: var(--text-secondary); font-size: 12.5px; margin-top: 12px; }
.legend { display: flex; flex-wrap: wrap; gap: 6px 18px; font-size: 12.5px; margin-top: 4px; }
.legend b { font-variant-numeric: tabular-nums; }
.sw { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px; vertical-align: -1px; }
.covered { background: var(--good); } .partial { background: var(--warning); } .missing { background: var(--critical); } .na { background: var(--neutral); }
.chip { display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; font-size: 12.5px; }
.chip::before { content: ""; width: 9px; height: 9px; border-radius: 50%; background: var(--neutral); flex: none; }
.chip.covered::before { background: var(--good); } .chip.partial::before { background: var(--warning); border-radius: 2px; }
.chip.missing::before { background: var(--critical); clip-path: polygon(50% 0, 100% 100%, 0 100%); border-radius: 0; }
.chip.covered, .chip.partial, .chip.missing { background: none; }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; } @media (max-width: 860px) { .cols { grid-template-columns: 1fr; } }
.rank { display: grid; grid-template-columns: minmax(110px, 34%) 1fr auto; gap: 5px 10px; align-items: center; margin-top: 10px; font-size: 13px; }
.rank .nm { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rank .nm small { color: var(--text-secondary); }
.bar { height: 12px; background: var(--surface-2); border-radius: 3px; overflow: hidden; } .bar i { display: block; height: 100%; border-radius: 0 3px 3px 0; }
.rank .val { font-variant-numeric: tabular-nums; color: var(--text-secondary); text-align: right; white-space: nowrap; }
.tablewrap { overflow-x: auto; margin-top: 10px; }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
th, td { text-align: left; padding: 6px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }
th { color: var(--text-secondary); font-weight: 600; white-space: nowrap; position: sticky; top: 0; background: var(--surface-1); cursor: pointer; user-select: none; }
th.num, td.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
td.mono, .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; }
td small { color: var(--text-secondary); }
.meter { display: inline-block; width: 54px; height: 6px; background: var(--surface-2); border-radius: 3px; vertical-align: middle; margin-right: 6px; overflow: hidden; }
.meter i { display: block; height: 100%; background: var(--accent); }
.more { margin-top: 10px; } .note { color: var(--text-secondary); font-size: 12.5px; margin-top: 10px; max-width: 90ch; }
#tip { position: fixed; pointer-events: none; background: var(--text-primary); color: var(--surface-1); padding: 6px 9px; border-radius: 6px;
  font-size: 12.5px; max-width: 320px; z-index: 10; display: none; box-shadow: 0 2px 10px rgba(0,0,0,.25); }
#tip b { display: block; font-size: 13.5px; }
a { color: var(--accent); }
</style>
</head>
<body>
<main>
<h1>Tree-sitter coverage of languages and file extensions</h1>
<p class="sub" id="lede"></p>

<div class="filters" role="group" aria-label="Scope">
  <label>Scope <select id="scope">
    <option value="code">Linguist: programming and markup languages</option>
    <option value="linguist">Linguist: all languages (with data and prose)</option>
    <option value="all">Every language of the taxonomy that claims an extension</option>
  </select></label>
  <label>Weight <select id="weight">
    <option value="files">files in Software Heritage</option>
    <option value="count">number of languages</option>
  </select></label>
</div>

<div class="tiles" id="tiles"></div>

<section class="card">
  <h2>Coverage, by files and by number of languages</h2>
  <p class="sub">The same languages, weighted two ways. Files: those of the language's primary extensions in Software Heritage, split evenly when several languages claim an extension.</p>
  <div id="segs"></div>
  <div class="legend" id="seglegend"></div>
</section>

<div class="cols">
  <section class="card">
    <h2>Grammars to improve</h2>
    <p class="sub">Languages with a grammar that does not yet support them well, by files not parsed cleanly.</p>
    <div class="rank" id="rank-partial"></div>
  </section>
  <section class="card">
    <h2>Languages without a grammar</h2>
    <p class="sub">By files in Software Heritage. A dot marks those for which a public grammar repository was found, untested.</p>
    <div class="rank" id="rank-missing"></div>
  </section>
</div>

<section class="card">
  <h2>Languages</h2>
  <div class="filters">
    <input type="search" id="q" placeholder="Search a language, grammar or extension" size="34" aria-label="Search languages">
    <span id="groupbtns"></span>
    <label>Status <select id="fine"><option value="">any</option></select></label>
    <span class="sub" id="count" style="margin:0"></span>
  </div>
  <div class="tablewrap"><table id="langs"><thead></thead><tbody></tbody></table></div>
  <button class="more" id="more-langs">Show more</button>
</section>

<section class="card">
  <h2>File extensions</h2>
  <p class="sub">Each extension with its candidate languages. A parse can tell candidates apart only where they have usable grammars (confirms, tells candidates apart, or near).</p>
  <div class="filters">
    <input type="search" id="qe" placeholder="Search an extension or a language" size="30" aria-label="Search extensions">
    <label>Grammars <select id="ek">
      <option value="">any</option><option value="all">usable for every candidate</option><option value="some">usable for some candidates</option>
      <option value="unusable">grammars, none usable</option><option value="none">no grammar</option></select></label>
    <label><input type="checkbox" id="amb"> several candidate languages only</label>
    <span class="sub" id="ecount" style="margin:0"></span>
  </div>
  <div class="tablewrap"><table id="exts"><thead></thead><tbody></tbody></table></div>
  <button class="more" id="more-exts">Show more</button>
</section>

<section class="card">
  <h2>Evolution</h2>
  <p class="sub">One row per recorded snapshot (Linguist's programming and markup languages). Record a snapshot after changing grammars or the benchmark: <span class="mono">bench/ts_dashboard.py --record "note"</span>.</p>
  <div class="tablewrap"><table id="hist"><thead></thead><tbody></tbody></table></div>
</section>

<p class="note" id="foot"></p>
</main>
<div id="tip" role="status"></div>
<script>
const D = __DATA__;
const ST = D.status, GROUPS = [["covered", "Covered"], ["partial", "Partly covered"], ["missing", "Missing"]];
const $ = s => document.querySelector(s);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const fmt = n => n >= 1e9 ? (n / 1e9).toFixed(2) + " G" : n >= 1e6 ? (n / 1e6).toFixed(1) + " M" : n >= 1e3 ? Math.round(n / 1e3) + " k" : String(n);
const pct = (a, b) => b ? (100 * a / b).toFixed(1) + " %" : "—";
const group = l => ST[l.s][0];
// files of the language that its grammar does not parse cleanly (all of them when there is no measure)
const gap = l => l.o >= 3 && !["permissive", "broken"].includes(l.s) ? l.f * (1 - l.c / l.o) : l.f;
const state = { scope: "code", weight: "files", q: "", group: "", fine: "", sort: "f", dir: -1, nl: 60, qe: "", ek: "", amb: false, ne: 60, esort: "f", edir: -1 };
const inScope = l => state.scope === "all" || (l.l && (state.scope === "linguist" || l.t === "programming" || l.t === "markup"));

const tip = $("#tip");
function hover(node, title, lines) {
  node.tabIndex = 0;
  const show = ev => { tip.replaceChildren(el("b", "", title), ...lines.map(t => el("div", "", t))); tip.style.display = "block"; move(ev); };
  const move = ev => { const r = node.getBoundingClientRect(), x = ev.clientX ?? r.left + r.width / 2, y = ev.clientY ?? r.bottom;
    tip.style.left = Math.min(x + 14, innerWidth - tip.offsetWidth - 8) + "px"; tip.style.top = Math.min(y + 14, innerHeight - tip.offsetHeight - 8) + "px"; };
  node.addEventListener("pointerenter", show); node.addEventListener("pointermove", move); node.addEventListener("focus", show);
  node.addEventListener("pointerleave", () => tip.style.display = "none"); node.addEventListener("blur", () => tip.style.display = "none");
}
const chip = (g, text) => el("span", "chip " + g, text);

function render() {
  const L = D.langs.filter(inScope), tot = L.reduce((a, l) => a + l.f, 0);
  const by = g => L.filter(l => group(l) === g);
  const files = ls => ls.reduce((a, l) => a + l.f, 0);
  const m = D.meta;
  $("#lede").textContent = `What a tree-sitter grammar supports well, partly, or not at all, and what is at stake. ` +
    `${m.grammars.measured} grammars measured on synid-bench (${m.grammars.pack} from tree-sitter-language-pack, ` +
    `${m.grammars.catalogue} harvested from a catalogue, ${m.grammars["other repositories"]} from other repositories, ${m.grammars.synthesized} synthesized). Snapshot of ${m.date}.`;

  // tiles
  const tiles = $("#tiles"); tiles.replaceChildren();
  const tile = (k, v, d) => { const t = el("div", "tile"); t.append(el("div", "k", k), el("div", "v", v), el("div", "d", d)); tiles.append(t); };
  tile("Languages in scope", L.length.toLocaleString(), `${fmt(tot)} files in Software Heritage`);
  for (const [g, name] of GROUPS) { const ls = by(g); tile(name, ls.length.toLocaleString(), `${pct(ls.length, L.length)} of languages · ${pct(files(ls), tot)} of files`); }
  const ue = D.exts.filter(e => e.k === "all" || e.k === "some");
  tile("Extensions with a usable grammar", ue.length.toLocaleString(), `of ${D.exts.length.toLocaleString()} · ${pct(ue.reduce((a, e) => a + e.f, 0), m.swh_total)} of all files with an extension`);

  // segmented bars
  const segs = $("#segs"); segs.replaceChildren();
  for (const [label, val, unit] of [["By files in Software Heritage", l => l.f, "files"], ["By number of languages", () => 1, "languages"]]) {
    const total = L.reduce((a, l) => a + val(l), 0);
    const head = el("div", "seglabel"); head.append(el("span", "", label), el("span", "", unit === "files" ? fmt(total) + " files" : total + " languages")); segs.append(head);
    const bar = el("div", "seg");
    for (const [g, name] of GROUPS) for (const s of Object.keys(ST).filter(s => ST[s][0] === g)) {
      const ls = L.filter(l => l.s === s), v = ls.reduce((a, l) => a + val(l), 0); if (!v) continue;
      const sp = el("span", g); sp.style.flex = `${v} 0 0`; bar.append(sp);
      hover(sp, ST[s][1], [`${name}`, unit === "files" ? `${fmt(v)} files (${pct(v, total)})` : `${v} languages (${pct(v, total)})`, `${ls.length} languages`]);
    }
    segs.append(bar);
  }
  const leg = $("#seglegend"); leg.replaceChildren();
  for (const [g, name] of GROUPS) { const ls = by(g); const s = el("span"); s.append(el("span", "sw " + g), document.createTextNode(name + " "), el("b", "", `${pct(files(ls), tot)} of files, ${pct(ls.length, L.length)} of languages`)); leg.append(s); }

  // rankings
  const rank = (id, ls, value, vlabel) => {
    const box = $(id); box.replaceChildren(); const top = ls.sort((a, b) => value(b) - value(a)).slice(0, 15), mx = value(top[0] || { f: 1 }) || 1;
    for (const l of top) {
      const nm = el("div", "nm"); nm.append(document.createTextNode(l.n + " "), el("small", "", l.r && group(l) === "missing" ? "● " + (l.x || "") : ST[l.s][1]));
      const bar = el("div", "bar"), i = el("i", group(l)); i.style.width = Math.max(1, 100 * value(l) / mx) + "%"; bar.append(i);
      hover(bar, l.n, [ST[l.s][1] + (l.g ? " — " + l.g : ""), `${fmt(l.f)} files in Software Heritage`,
        l.o ? `${l.c} of ${l.o} benchmark files parse cleanly` + (l.w ? `, ${l.w} more within 1 %` : "") : "no benchmark file parsed", l.r ? "repository: " + l.r.replace("https://", "") : ""].filter(Boolean));
      box.append(nm, bar, el("div", "val", vlabel(l)));
    }
    if (!top.length) box.append(el("div", "note", "None in this scope."));
  };
  rank("#rank-partial", by("partial"), state.weight === "files" ? gap : l => l.o ? 1 - l.c / l.o : 1, l => state.weight === "files" ? fmt(gap(l)) : (l.o ? pct(l.o - l.c, l.o) + " fail" : "not measured"));
  rank("#rank-missing", by("missing"), l => l.f, l => fmt(l.f));

  // languages table
  const cols = [["n", "Language"], ["s", "Status"], ["g", "Grammar"], ["x", "Extensions"], ["f", "Files in SWH", 1], ["cr", "Parses its own files", 1], ["fa", "Accepts other files", 1], ["gap", "Files at stake", 1]];
  const key = { cr: l => l.o ? l.c / l.o : -1, gap: gap, fa: l => l.fa ?? -1, s: l => Object.keys(ST).indexOf(l.s) };
  const get = (l, k) => key[k] ? key[k](l) : l[k];
  const q = state.q.toLowerCase();
  let T = L.filter(l => (!state.group || group(l) === state.group) && (!state.fine || l.s === state.fine) && (!q || (l.n + " " + l.g + " " + l.x).toLowerCase().includes(q)));
  T.sort((a, b) => { const x = get(a, state.sort), y = get(b, state.sort); return (typeof x === "string" ? x.localeCompare(y) : x - y) * state.dir; });
  $("#count").textContent = `${T.length.toLocaleString()} languages, ${fmt(files(T))} files`;
  const head = el("tr"); for (const [k, name, num] of cols) { const th = el("th", num ? "num" : "", name + (state.sort === k ? (state.dir < 0 ? " ↓" : " ↑") : ""));
    th.onclick = () => { state.dir = state.sort === k ? -state.dir : (num ? -1 : 1); state.sort = k; render(); }; head.append(th); }
  $("#langs thead").replaceChildren(head);
  const body = $("#langs tbody"); body.replaceChildren();
  for (const l of T.slice(0, state.nl)) {
    const tr = el("tr"); const td = (c, cls) => { const t = el("td", cls || ""); if (c instanceof Node) t.append(c); else t.textContent = c; tr.append(t); return t; };
    const name = td(l.n); if (l.t) name.append(document.createTextNode(" "), el("small", "", l.t));
    td(chip(group(l), ST[l.s][1]));
    const g = td(l.g || (l.r ? "" : "—"), "mono"); if (!l.g && l.r) { const a = el("a", "", "repository"); a.href = l.r; a.rel = "noopener"; g.append(a); }
    td(l.x, "mono"); td(fmt(l.f), "num");
    const cr = el("span"); if (l.o) { const mt = el("span", "meter"), i = el("i"); i.style.width = 100 * l.c / l.o + "%"; mt.append(i); cr.append(mt, document.createTextNode(`${l.c}/${l.o}`)); } else cr.textContent = "—";
    td(cr, "num"); td(l.fa == null ? "—" : (100 * l.fa).toFixed(1) + " %", "num"); td(group(l) === "covered" && l.o ? fmt(gap(l)) : fmt(gap(l)), "num");
    body.append(tr);
  }
  $("#more-langs").hidden = T.length <= state.nl;

  // extensions table
  const KN = { all: ["covered", "Usable for every candidate"], some: ["partial", "Usable for some"], unusable: ["partial", "Grammars, none usable"], none: ["missing", "No grammar"] };
  const qe = state.qe.toLowerCase();
  let E = D.exts.filter(e => (!state.ek || e.k === state.ek) && (!state.amb || e.c.length > 1) && (!qe || (e.e + " " + e.c.map(c => c[0]).join(" ")).toLowerCase().includes(qe)));
  E.sort((a, b) => state.esort === "e" ? a.e.localeCompare(b.e) * state.edir : state.esort === "c" ? (a.c.length - b.c.length) * state.edir : (a.f - b.f) * state.edir);
  $("#ecount").textContent = `${E.length.toLocaleString()} extensions, ${fmt(E.reduce((a, e) => a + e.f, 0))} files`;
  const eh = el("tr"); for (const [k, name, num] of [["e", "Extension"], ["f", "Files in SWH", 1], ["k", "Grammars"], ["c", "Candidate languages"]]) {
    const th = el("th", num ? "num" : "", name + (state.esort === k ? (state.edir < 0 ? " ↓" : " ↑") : "")); th.onclick = () => { state.edir = state.esort === k ? -state.edir : (k === "e" ? 1 : -1); state.esort = k; render(); }; eh.append(th); }
  $("#exts thead").replaceChildren(eh);
  const eb = $("#exts tbody"); eb.replaceChildren();
  for (const e of E.slice(0, state.ne)) {
    const tr = el("tr"); tr.append(el("td", "mono", e.e), el("td", "num", fmt(e.f)));
    const k = el("td"); k.append(chip(KN[e.k][0], KN[e.k][1])); tr.append(k);
    const c = el("td"); e.c.forEach(([l, v], i) => { if (i) c.append(document.createTextNode("  ")); c.append(chip(ST[v] ? ST[v][0] : "missing", l)); c.lastChild.title = ST[v] ? ST[v][1] : "No grammar"; c.lastChild.style.marginRight = "12px"; }); tr.append(c);
    eb.append(tr);
  }
  $("#more-exts").hidden = E.length <= state.ne;

  // evolution
  const hh = el("tr"); for (const n of ["Date", "Grammars measured", "Languages", "Covered", "Partly", "Missing", "Files: covered", "partly", "missing", "Note"]) hh.append(el("th", "", n));
  $("#hist thead").replaceChildren(hh); const hb = $("#hist tbody"); hb.replaceChildren();
  const delta = (h, p, k, unit) => { const t = el("td", "num", h[k] + (unit || "")); if (p && h[k] !== p[k]) t.append(el("small", "", ` (${h[k] > p[k] ? "+" : ""}${Math.round((h[k] - p[k]) * 10) / 10})`)); return t; };
  D.history.forEach((h, i) => { const p = D.history[i - 1], tr = el("tr"); tr.append(el("td", "", h.date), delta(h, p, "grammars"), delta(h, p, "languages"), delta(h, p, "covered"), delta(h, p, "partial"), delta(h, p, "missing"),
    delta(h, p, "covered_files", " %"), delta(h, p, "partial_files", " %"), delta(h, p, "missing_files", " %"), el("td", "", h.note || "")); hb.append(tr); });
  if (!D.history.length) hb.append(el("tr")).append(el("td", "note", "No snapshot recorded yet."));

  $("#foot").textContent = `Verdicts are measured on synid-bench (13,043 labelled files): "covered" means the grammar parses at least 70 % of the language's benchmark files cleanly ` +
    `(confirms: and at most 2 % of other files); "partly" covers grammars that leave small errors, fail most files, accept almost anything, hang, were not measurable (fewer than 3 files), or belong to another language. ` +
    `Files per language come from extension counts in Software Heritage and are approximate; rates often rest on fewer than 30 files. "Files at stake": the language's files times the share of benchmark files its grammar does not parse cleanly (all of them without a measure).`;
}

const gb = $("#groupbtns");
for (const [g, name] of [["", "All"], ...GROUPS]) { const b = el("button", "", name); b.setAttribute("aria-pressed", g === ""); b.onclick = () => { state.group = g; state.nl = 60; [...gb.children].forEach(c => c.setAttribute("aria-pressed", c === b)); render(); }; gb.append(b, document.createTextNode(" ")); }
for (const s of Object.keys(ST)) { const o = el("option", "", ST[s][1]); o.value = s; $("#fine").append(o); }
const bind = (id, k, ev) => $(id).addEventListener(ev || "change", e => { state[k] = e.target.type === "checkbox" ? e.target.checked : e.target.value; state.nl = state.ne = 60; render(); });
bind("#scope", "scope"); bind("#weight", "weight"); bind("#fine", "fine"); bind("#q", "q", "input"); bind("#qe", "qe", "input"); bind("#ek", "ek"); bind("#amb", "amb");
$("#more-langs").onclick = () => { state.nl += 200; render(); }; $("#more-exts").onclick = () => { state.ne += 200; render(); };
render();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
