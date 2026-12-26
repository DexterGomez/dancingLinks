#!/usr/bin/env python3
"""
visualize.py — Runs DLX (dlx.py) on one or more problems and generates a
self-contained interactive HTML player that visualizes every step of the
search: column choice, cover/uncover (the "dance"), row selection,
backtracking, and solutions found.

The generated HTML embeds the event trace as compact JSON and needs no
server, no network, and no external libraries — just open it in a browser.
Light theme; large matrices are row-virtualized so big problems (e.g.
Scott's pentominoes with 1568 rows x 72 columns) stay responsive.

Usage:
    python3 visualize.py --out out/dancing-links.html
    python3 visualize.py --problems matrix3,queens:4,queens:6 --out out/demo.html
    python3 visualize.py --problems pentomino:x23,pentomino:x24,pentomino:x33 \
        --out out/scott-pentomino.html
"""

import argparse
import json
import os

from dlx import DLX, Tracer, build_problem

DEFAULT_PROBLEMS = ["matrix3", "queens:4", "queens:6", "queens:8",
                    "pentomino:x23", "pentomino:x24", "pentomino:x33"]

EVENT_TYPES = ["enter", "choose", "cover", "uncover",
               "select", "deselect", "deadend", "solution"]


def encode_events(events):
    """Compact array encoding of trace events (decoded in the player):
      enter:     [t, d, u, n]
      choose:    [t, d, c, s, u, n]
      cover etc: [t, d, c, u, n]
      select etc:[t, d, r, u, n]
      solution:  [t, d, k, u, n]
    """
    out = []
    for e in events:
        t = EVENT_TYPES.index(e["t"])
        row = [t, e["d"]]
        if e["t"] == "choose":
            row += [e["c"], e["s"]]
        elif e["t"] in ("cover", "uncover", "deadend"):
            row += [e["c"]]
        elif e["t"] in ("select", "deselect"):
            row += [e["r"]]
        elif e["t"] == "solution":
            row += [e["k"]]
        row += [e["u"], e["n"]]
        out.append(row)
    return out


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dancing Links — DLX step visualizer</title>
<style>
  :root {
    color-scheme: light;
    --bg: #f2f5fa; --panel: #ffffff; --panel2: #edf1f7; --line: #d3dce8;
    --text: #1b2733; --dim: #5a6b80; --faint: #93a2b5;
    --blue: #1673b1; --blue-ghost: #c9e0f0; --blue-dim: #6f97b8;
    --green: #1f8a4c; --green-ghost: #cdebd6;
    --amber: #a86400; --red: #c92a2a; --gold: #8a6400; --purple: #7a4fa3;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--text);
         font: 14px/1.45 -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
  header { padding: 14px 20px 10px; border-bottom: 1px solid var(--line);
           display: flex; flex-wrap: wrap; gap: 12px; align-items: baseline; }
  h1 { font-size: 18px; margin: 0; font-weight: 650; }
  h1 .sub { color: var(--dim); font-weight: 400; font-size: 13px; }
  #problemSelect { background: var(--panel); color: var(--text); border: 1px solid var(--line);
                   border-radius: 6px; padding: 5px 8px; font-size: 13px; max-width: 560px; }
  .badge { font-size: 11px; color: var(--dim); border: 1px solid var(--line);
           border-radius: 10px; padding: 2px 8px; }
  #controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center;
              padding: 10px 20px; border-bottom: 1px solid var(--line);
              background: var(--panel); position: sticky; top: 0; z-index: 5; }
  button { background: var(--panel2); color: var(--text); border: 1px solid var(--line);
           border-radius: 6px; padding: 5px 11px; font-size: 13px; cursor: pointer; }
  button:hover { border-color: var(--blue); }
  button:disabled { opacity: 0.35; cursor: default; border-color: var(--line); }
  button.primary { background: #dcebfb; border-color: #9fc2e8; color: #14406b; }
  #speed { width: 130px; accent-color: var(--blue); }
  .stat { font-variant-numeric: tabular-nums; font-size: 12px; color: var(--dim); }
  .stat b { color: var(--text); font-weight: 600; }
  #main { display: flex; gap: 16px; padding: 16px 20px; align-items: flex-start; }
  #left { flex: 1 1 auto; min-width: 0; }
  #right { flex: 0 0 340px; display: flex; flex-direction: column; gap: 12px; }
  .panel { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; }
  .panel h2 { margin: 0 0 8px; font-size: 12px; text-transform: uppercase;
              letter-spacing: 0.08em; color: var(--dim); font-weight: 600; }
  #gridWrap { overflow: auto; max-height: 62vh; border: 1px solid var(--line);
              border-radius: 6px; background: var(--panel); }
  #gridHead { display: grid; column-gap: 2px; position: sticky; top: 0; z-index: 3;
              background: var(--panel); padding: 2px 2px 4px; }
  #gridBody { position: relative; }
  .colhead { text-align: center; font-size: 11px; padding: 3px 0 2px; border-radius: 4px;
             color: var(--text); border: 1px solid transparent; }
  .colhead .s { display: block; font-size: 10px; color: var(--dim); font-variant-numeric: tabular-nums; }
  .colhead.secondary .nm { color: var(--purple); font-style: italic; }
  .colhead.covered { opacity: 0.38; }
  .colhead.covered .nm { text-decoration: line-through; }
  .colhead.current { border-color: var(--amber); background: #fdf0dc; }
  .colhead.dead { border-color: var(--red); background: #fbe3e3; }
  .colhead.covered.dead { opacity: 1; }
  .rowlabel { font-size: 11px; color: var(--dim); display: flex; align-items: center;
              padding-right: 8px; white-space: nowrap; overflow: hidden; }
  .rowlabel.removed { opacity: 0.38; text-decoration: line-through; }
  .rowlabel.instack { color: var(--green); }
  .rowlabel.current { color: var(--amber); font-weight: 700; }
  .cell { height: 24px; border-radius: 4px; display: flex; align-items: center;
          justify-content: center; font-size: 11px; background: var(--panel2); color: var(--faint); }
  .cell.one { background: var(--blue); color: #ffffff; font-weight: 700; }
  .cell.one.ghost { background: var(--blue-ghost); color: #2c5f86; font-weight: 400; }
  .cell.rowdead { opacity: 0.30; }
  .cell.coldead { opacity: 0.30; }
  .cell.instack { background: var(--green); color: #ffffff; }
  .cell.instack.ghost { background: var(--green-ghost); color: #1f5c38; }
  .cell.current { outline: 2px solid var(--amber); outline-offset: -2px; }
  #legend { margin-top: 8px; font-size: 11px; color: var(--dim); display: flex;
            flex-wrap: wrap; gap: 12px; }
  #legend span { display: inline-flex; align-items: center; gap: 5px; }
  .sw { width: 12px; height: 12px; border-radius: 3px; display: inline-block; }
  #viewToggle { display: none; gap: 4px; }
  #viewToggle button.active { background: #dcebfb; border-color: #9fc2e8; color: #14406b; }
  #board { display: grid; gap: 3px; width: min(430px, 100%); }
  .bcell { aspect-ratio: 1; border-radius: 5px; background: var(--panel2); border: 1px solid var(--line);
           display: flex; align-items: center; justify-content: center; font-weight: 700;
           font-size: clamp(10px, 2.2vw, 17px); }
  .bcell.vacant { background: repeating-linear-gradient(45deg, #e3e8f0, #e3e8f0 6px, #d5dce8 6px, #d5dce8 12px); }
  .bcell.spent { background: #e9edf4; color: var(--faint); }
  .bcell.current { outline: 2px dashed var(--amber); outline-offset: 1px; }
  .bcell.chosen { outline: 2px solid var(--amber); outline-offset: 1px; }
  .bcell.dead { outline: 2px solid var(--red); outline-offset: 1px; }
  #boardLegend { margin-top: 8px; font-size: 11px; color: var(--dim); display: flex;
                 flex-wrap: wrap; gap: 12px; }
  #sizeList { display: flex; flex-direction: column; gap: 3px; max-height: 240px; overflow: auto; }
  .sizrow { display: grid; grid-template-columns: 52px 1fr 34px; gap: 6px; align-items: center;
            font-size: 11px; padding: 1px 4px; border-radius: 4px; border: 1px solid transparent; }
  .sizrow .nm { font-variant-numeric: tabular-nums; }
  .sizrow.secondary .nm { color: var(--purple); font-style: italic; }
  .sizrow.covered { opacity: 0.38; }
  .sizrow.covered .nm { text-decoration: line-through; }
  .sizrow.current { border-color: var(--amber); background: #fdf0dc; }
  .sizrow .bar { height: 8px; border-radius: 3px; background: var(--blue-ghost); }
  .sizrow .val { text-align: right; color: var(--dim); font-variant-numeric: tabular-nums; }
  .sizrow .min { color: var(--amber); font-size: 9px; margin-left: 3px; }
  #stackList { font-size: 12px; display: flex; flex-direction: column; gap: 3px; }
  .stackitem { padding: 3px 8px; border-radius: 5px; background: var(--panel2); }
  .stackitem .d { color: var(--dim); font-size: 10px; margin-right: 6px; }
  .stackitem.top { outline: 1px solid var(--amber); }
  .stackitem .names { color: var(--dim); font-size: 11px; }
  #log { height: 260px; overflow: auto; font-size: 11.5px;
         font-family: ui-monospace, "SF Mono", Menlo, monospace; }
  .logitem { padding: 1px 6px; border-radius: 4px; cursor: pointer; white-space: nowrap;
             overflow: hidden; text-overflow: ellipsis; color: var(--dim); }
  .logitem:hover { background: var(--panel2); }
  .logitem.current { background: #e2ebf6; color: var(--text); }
  .logitem.t-cover { color: var(--blue); }
  .logitem.t-uncover { color: var(--blue-dim); }
  .logitem.t-select { color: var(--green); }
  .logitem.t-choose { color: var(--amber); }
  .logitem.t-deadend { color: var(--red); }
  .logitem.t-solution { color: var(--gold); font-weight: 700; }
  .logitem.t-enter { color: var(--faint); }
  #solutions { display: flex; flex-wrap: wrap; gap: 6px; max-height: 120px; overflow: auto; }
  .chip { font-size: 11px; padding: 3px 9px; border-radius: 10px; cursor: pointer;
          background: var(--panel2); border: 1px solid var(--line); color: var(--dim); }
  .chip.found { border-color: var(--gold); color: var(--gold); }
  .chip:hover { border-color: var(--blue); }
  #banner { display: none; padding: 8px 20px; background: #fdf3d7;
            color: var(--gold); font-weight: 600; border-bottom: 1px solid var(--line); }
  footer { padding: 10px 20px 18px; color: var(--faint); font-size: 11px; }
  kbd { background: var(--panel2); border: 1px solid var(--line); border-radius: 4px;
        padding: 0 5px; font-size: 10px; font-family: inherit; }
</style>
</head>
<body>
<header>
  <h1>Dancing Links <span class="sub">— Knuth's Algorithm X / DLX, step by step</span></h1>
  <select id="problemSelect"></select>
  <span class="badge" id="heuristicBadge"></span>
</header>
<div id="banner"></div>
<div id="controls">
  <button id="btnReset" title="Reset (Home)">⏮</button>
  <button id="btnBack" title="Step back (←)">◀</button>
  <button id="btnPlay" class="primary" title="Play/pause (Space)">▶</button>
  <button id="btnFwd" title="Step forward (→)">▶|</button>
  <button id="btnEnd" title="Jump to end (End)">⏭</button>
  <button id="btnNextSol" title="Jump to next solution">★ next</button>
  <label class="stat">speed <input type="range" id="speed" min="0" max="100" value="30"></label>
  <label class="stat"><input type="checkbox" id="follow" checked> follow row</label>
  <span id="viewToggle">
    <button data-view="matrix">Matrix</button>
    <button data-view="board">Board</button>
  </span>
  <span class="stat">step <b id="stStep">0/0</b></span>
  <span class="stat">depth <b id="stDepth">0</b></span>
  <span class="stat">nodes <b id="stNodes">0</b></span>
  <span class="stat">updates <b id="stUpdates">0</b></span>
  <span class="stat">solutions <b id="stSols">0</b></span>
</div>
<div id="main">
  <div id="left">
    <div class="panel" id="matrixPanel">
      <h2>Matrix — rows are candidate placements, columns are constraints</h2>
      <div id="gridWrap"><div id="gridHead"></div><div id="gridBody"></div></div>
      <div id="legend">
        <span><span class="sw" style="background:var(--blue)"></span>active 1</span>
        <span><span class="sw" style="background:var(--blue-ghost)"></span>removed 1</span>
        <span><span class="sw" style="background:var(--green)"></span>in partial solution</span>
        <span><span class="sw" style="background:var(--amber)"></span>current row / column</span>
        <span><span style="color:var(--purple);font-style:italic">italic</span>&nbsp;secondary column (covered at most once)</span>
      </div>
    </div>
    <div class="panel" id="boardPanel" style="display:none; margin-top:12px">
      <h2>Board — pieces in the current partial solution</h2>
      <div id="board"></div>
      <div id="boardLegend">
        <span><span class="sw" style="background:repeating-linear-gradient(45deg,#e3e8f0,#e3e8f0 4px,#d5dce8 4px,#d5dce8 8px)"></span>vacant center</span>
        <span><span class="sw" style="background:#e9edf4"></span>cell constraint covered (unavailable)</span>
        <span><span class="sw" style="outline:2px dashed var(--amber); outline-offset:1px"></span>current try</span>
        <span><span class="sw" style="outline:2px solid var(--amber); outline-offset:1px"></span>column being branched on</span>
      </div>
    </div>
    <div class="panel" style="margin-top:12px">
      <h2>Solutions found — click to jump to the moment</h2>
      <div id="solutions"></div>
    </div>
  </div>
  <div id="right">
    <div class="panel">
      <h2>Column sizes S (header-list order)</h2>
      <div id="sizeList"></div>
    </div>
    <div class="panel">
      <h2>Partial solution (chosen rows)</h2>
      <div id="stackList"></div>
    </div>
    <div class="panel">
      <h2>Event log — click an entry to jump</h2>
      <div id="log"></div>
    </div>
  </div>
</div>
<footer>
  Faithful implementation of D. E. Knuth, <i>Dancing Links</i> (arXiv:cs/0011047v1, 2000) —
  validated against the paper's published tables (see test_dlx.py).
  Keys: <kbd>Space</kbd> play/pause · <kbd>←</kbd>/<kbd>→</kbd> step · <kbd>Home</kbd> reset · <kbd>End</kbd> jump to end.
</footer>
<script>
"use strict";
const DATA = /*__DATA__*/;
const TYPES = ["enter","choose","cover","uncover","select","deselect","deadend","solution"];

let P = null;
let S = { i: -1, covered: new Set(), stack: [], curCol: -1, depth: 0,
          nodes: 0, updates: 0, found: new Set() };
let D = null, timer = null, playing = false;
const $ = id => document.getElementById(id);

// ---------- trace decoding ----------
function decodeEvents(arrs) {
  return arrs.map(a => {
    const t = TYPES[a[0]], ev = { t, d: a[1] };
    let i = 2;
    if (t === "choose") { ev.c = a[i++]; ev.s = a[i++]; }
    else if (t === "cover" || t === "uncover" || t === "deadend") { ev.c = a[i++]; }
    else if (t === "select" || t === "deselect") { ev.r = a[i++]; }
    else if (t === "solution") { ev.k = a[i++]; }
    ev.u = a[i++]; ev.n = a[i++];
    return ev;
  });
}

// ---------- problem loading ----------
function loadProblem(idx) {
  P = DATA.problems[idx];
  if (Array.isArray(P.events[0])) P.events = decodeEvents(P.events);
  P.rowSets = P.rows.map(r => new Set(r));
  P.solutionEvent = {};
  P.events.forEach((ev, i) => { if (ev.t === "solution") P.solutionEvent[ev.k] = i; });
  if (P.board) {
    const B = P.board;
    if (B.kind === "queens") {
      // reverse maps from column constraints to board coordinates
      B.rankCol = []; B.fileCol = []; B.diagACol = {}; B.diagBCol = {};
      B.columns.forEach((info, c) => {
        const [t, v] = info;
        if (t === "R") B.rankCol[v] = c;
        else if (t === "F") B.fileCol[v] = c;
        else if (t === "A") B.diagACol[v] = c;
        else B.diagBCol[v] = c;
      });
    } else {
      // reverse map: "r,c" -> cell column index (cell columns start at 12)
      B.colOfCell = {};
      B.cellCoords.forEach(([r, c], i) => { B.colOfCell[r + "," + c] = 12 + i; });
    }
  }
  $("heuristicBadge").textContent =
    (P.heuristic === "S" ? "S heuristic: branch on minimum-size column" : "leftmost-column heuristic")
    + " · " + P.stats.nodes.toLocaleString() + " nodes · "
    + P.stats.updates.toLocaleString() + " updates · "
    + P.stats.n_solutions.toLocaleString() + " solution(s)";
  buildGrid(); buildSizePanel(); buildSolutionChips(); buildBoard();
  pause(); reset();
}

// ---------- state ----------
function reset() {
  S = { i: -1, covered: new Set(), stack: [], curCol: -1, depth: 0,
        nodes: 0, updates: 0, found: new Set() };
  render();
}
function applyEvent(ev) {
  S.i++;
  switch (ev.t) {
    case "enter":    S.depth = ev.d; break;
    case "choose":   S.curCol = ev.c; S.depth = ev.d; break;
    case "cover":    S.covered.add(ev.c); break;
    case "uncover":  S.covered.delete(ev.c); break;
    case "select":   S.stack.push({ d: ev.d, r: ev.r }); break;
    case "deselect": S.stack.pop(); break;
    case "solution": S.found.add(ev.k); break;
  }
  S.updates = ev.u; S.nodes = ev.n;
}
function seek(i) {
  i = Math.max(-1, Math.min(i, P.events.length - 1));
  reset();
  for (let k = 0; k <= i; k++) applyEvent(P.events[k]);
  render();
}
function stepFwd() { if (S.i < P.events.length - 1) { applyEvent(P.events[S.i + 1]); render(); } else pause(); }
function stepBack() { seek(S.i - 1); }

// ---------- playback ----------
function speedEPS() { return Math.pow(10, 0.7 + $("speed").value / 100 * 3.3); }
function tick() {
  if (!playing) return;
  const eps = speedEPS();
  const perTick = Math.max(1, Math.round(eps / 30));
  for (let k = 0; k < perTick && S.i < P.events.length - 1; k++) applyEvent(P.events[S.i + 1]);
  render();
  if (S.i >= P.events.length - 1) { pause(); return; }
  timer = setTimeout(tick, Math.max(1, 1000 / Math.min(eps, perTick * 30)));
}
function play() {
  if (S.i >= P.events.length - 1) seek(-1);
  playing = true; $("btnPlay").textContent = "⏸"; tick();
}
function pause() { playing = false; clearTimeout(timer); $("btnPlay").textContent = "▶"; }

// ---------- matrix grid (row-virtualized) ----------
const ROW_H = 26, OVERSCAN = 10, LABEL_W = 72;
let colHeadEls = [], rowEls = new Map(), winStart = -1;
let HEAD_H = 34, CONTENT_W = 0, CELL_PX = 30;

function gridTemplate() {
  return LABEL_W + "px repeat(" + P.colNames.length + ", " + CELL_PX + "px)";
}
function buildGrid() {
  const nC = P.colNames.length;
  CELL_PX = nC > 60 ? 20 : nC > 24 ? 22 : nC > 14 ? 26 : 30;
  CONTENT_W = LABEL_W + nC * (CELL_PX + 2) + 4;
  const tpl = gridTemplate();
  const head = $("gridHead");
  head.style.gridTemplateColumns = tpl;
  head.style.width = CONTENT_W + "px";
  head.innerHTML = "";
  head.appendChild(document.createElement("div"));
  colHeadEls = [];
  for (let c = 0; c < nC; c++) {
    const h = document.createElement("div");
    h.className = "colhead" + (c >= P.primaryCount ? " secondary" : "");
    h.innerHTML = '<span class="nm">' + P.colNames[c] + '</span><span class="s"></span>';
    h.title = (c >= P.primaryCount ? "secondary column: covered at most once" : "primary column: covered exactly once");
    head.appendChild(h); colHeadEls.push(h);
  }
  HEAD_H = head.offsetHeight || 34;
  const body = $("gridBody");
  body.style.width = CONTENT_W + "px";
  body.style.height = (P.rows.length * ROW_H) + "px";
  winStart = -1;
  renderWindow(0);
  $("gridWrap").onscroll = onScroll;
}
function renderWindow(start) {
  const wrap = $("gridWrap");
  start = Math.max(0, Math.min(start, P.rows.length - 1));
  const visible = Math.ceil(wrap.clientHeight / ROW_H) + 2 * OVERSCAN;
  const end = Math.min(P.rows.length, start + visible);
  winStart = start;
  const body = $("gridBody");
  body.querySelectorAll(".mrow").forEach(e => e.remove());
  rowEls = new Map();
  const tpl = gridTemplate();
  for (let r = start; r < end; r++) {
    const row = document.createElement("div");
    row.className = "mrow";
    row.style.cssText = "position:absolute;top:" + (r * ROW_H) + "px;left:0;width:" + CONTENT_W +
      "px;display:grid;grid-template-columns:" + tpl + ";column-gap:2px;height:24px";
    const lab = document.createElement("div");
    lab.className = "rowlabel";
    lab.textContent = P.rowLabels[r];
    lab.title = P.rows[r].map(c => P.colNames[c]).join(" ");
    row.appendChild(lab);
    const cells = [];
    for (let c = 0; c < P.colNames.length; c++) {
      const cell = document.createElement("div");
      cell.className = "cell";
      if (P.rowSets[r].has(c)) cell.textContent = "1";
      row.appendChild(cell); cells.push(cell);
    }
    body.appendChild(row);
    rowEls.set(r, { label: lab, cells });
  }
  applyRowStates();
}
function onScroll() {
  const wrap = $("gridWrap");
  const y = Math.max(0, wrap.scrollTop - HEAD_H);
  const start = Math.max(0, Math.floor(y / ROW_H) - OVERSCAN);
  if (start !== winStart) renderWindow(start);
}
// ---------- board view (geometric, for placement problems) ----------
const PIECE_ORDER = ["F","I","L","P","N","T","U","V","W","X","Y","Z"];
const PIECE_COLORS = ["#e6194b","#3cb44b","#ffe119","#4363d8","#f58231","#911eb4",
                      "#42d4d4","#f032e6","#bcf60c","#fabebe","#008080","#e6beff"];
const TILING_LEGEND = '<span><span class="sw" style="background:repeating-linear-gradient(45deg,#e3e8f0,#e3e8f0 4px,#d5dce8 4px,#d5dce8 8px)"></span>vacant center</span>'
  + '<span><span class="sw" style="background:#e9edf4"></span>cell constraint covered</span>'
  + '<span><span class="sw" style="outline:2px dashed var(--amber);outline-offset:1px"></span>current try</span>'
  + '<span><span class="sw" style="outline:2px solid var(--amber);outline-offset:1px"></span>column being branched on</span>';
const QUEENS_LEGEND = '<span><span class="sw" style="background:#6a3fa0;color:#fff">♛</span>queen in partial solution</span>'
  + '<span><span class="sw" style="background:#e9edf4"></span>rank/file/diagonal covered</span>'
  + '<span><span class="sw" style="outline:2px dashed var(--amber);outline-offset:1px"></span>current try</span>'
  + '<span><span class="sw" style="outline:2px solid var(--amber);outline-offset:1px"></span>constraint being branched on</span>';
let boardCells = [];
function pieceColor(name) {
  const i = PIECE_ORDER.indexOf(name);
  return PIECE_COLORS[i < 0 ? 0 : i];
}
function textOn(hex) {
  const n = parseInt(hex.slice(1), 16);
  const lum = 0.299 * ((n >> 16) & 255) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255);
  return lum > 150 ? "#1b2733" : "#ffffff";
}
function buildBoard() {
  const panel = $("boardPanel");
  if (!P.board) {
    panel.style.display = "none";
    $("viewToggle").style.display = "none";
    $("matrixPanel").style.display = "block";
    return;
  }
  $("viewToggle").style.display = "inline-flex";
  const b = $("board");
  const n = P.board.size;
  b.style.gridTemplateColumns = "repeat(" + n + ", 1fr)";
  b.style.width = "min(" + (n > 12 ? 540 : 430) + "px, 100%)";
  b.innerHTML = "";
  boardCells = [];
  const vacant = new Set((P.board.vacant || []).map(([r, c]) => r * n + c));
  for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) {
    const cell = document.createElement("div");
    cell.className = "bcell" + (vacant.has(r * n + c) ? " vacant" : "");
    b.appendChild(cell); boardCells.push(cell);
  }
  $("boardLegend").innerHTML = P.board.kind === "queens" ? QUEENS_LEGEND : TILING_LEGEND;
  setView("board");  // geometric problems default to the board view
}
function setView(view) {
  $("matrixPanel").style.display = view === "matrix" ? "block" : "none";
  $("boardPanel").style.display = (view === "board" && P.board) ? "block" : "none";
  document.querySelectorAll("#viewToggle button").forEach(btn =>
    btn.classList.toggle("active", btn.dataset.view === view));
}
function renderBoard() {
  if (!P.board) return;
  if (P.board.kind === "queens") renderQueensBoard();
  else renderTilingBoard();
}
function onConstraint(info, r, c, n) {
  const [t, v] = info;
  if (t === "R") return r === v;
  if (t === "F") return c === v;
  if (t === "A") return r + c === v;
  return n - 1 - r + c === v;  // "B"
}
function renderQueensBoard() {
  const B = P.board, n = B.size;
  // Occupied cells: cell index -> isCurrent
  const occ = new Map();
  S.stack.forEach((s, idx) => {
    const [r, c] = B.placements[s.r];
    occ.set(r * n + c, idx === S.stack.length - 1);
  });
  const ev = S.i >= 0 ? P.events[S.i] : null;
  const curInfo = S.curCol >= 0 ? B.columns[S.curCol] : null;
  const deadInfo = ev && ev.t === "deadend" ? B.columns[ev.c] : null;
  for (let i = 0; i < boardCells.length; i++) {
    const cell = boardCells[i];
    const r = Math.floor(i / n), c = i % n;
    let cls = "bcell";
    cell.style.background = ""; cell.style.color = ""; cell.textContent = "";
    const o = occ.get(i);
    if (o !== undefined) {
      cell.style.background = "#6a3fa0";
      cell.style.color = "#ffffff";
      cell.textContent = "♛";
      if (o) cls += " current";
    } else {
      const spent = S.covered.has(B.rankCol[r]) || S.covered.has(B.fileCol[c])
        || S.covered.has(B.diagACol[r + c]) || S.covered.has(B.diagBCol[n - 1 - r + c]);
      if (spent) cls += " spent";
    }
    if (curInfo && onConstraint(curInfo, r, c, n)) cls += " chosen";
    if (deadInfo && onConstraint(deadInfo, r, c, n)) cls += " dead";
    cell.className = cls;
  }
}
function renderTilingBoard() {
  const n = P.board.size;
  const vacant = new Set((P.board.vacant || []).map(([r, c]) => r * n + c));
  // Occupied cells: cell index -> {piece, current}
  const occ = new Map();
  S.stack.forEach((s, idx) => {
    const row = P.rows[s.r];
    const piece = P.colNames[row[0]];
    const current = idx === S.stack.length - 1;
    for (const c of row.slice(1)) {
      const [r, cc] = P.board.cellCoords[c - 12];
      occ.set(r * n + cc, { piece, current });
    }
  });
  const ev = S.i >= 0 ? P.events[S.i] : null;
  for (let i = 0; i < boardCells.length; i++) {
    const cell = boardCells[i];
    const r = Math.floor(i / n), c = i % n;
    let cls = "bcell";
    cell.style.background = ""; cell.style.color = ""; cell.textContent = "";
    if (vacant.has(i)) {
      cls += " vacant";
    } else {
      const o = occ.get(i);
      const colIdx = P.board.colOfCell[r + "," + c];
      if (o) {
        const color = pieceColor(o.piece);
        cell.style.background = color;
        cell.style.color = textOn(color);
        cell.textContent = o.piece;
        if (o.current) cls += " current";
      } else if (S.covered.has(colIdx)) {
        cls += " spent";
      }
      if (S.curCol === colIdx) cls += " chosen";
      if (ev && ev.t === "deadend" && ev.c === colIdx) cls += " dead";
    }
    cell.className = cls;
  }
}

function buildSizePanel() {
  const list = $("sizeList");
  list.innerHTML = ""; sizeRowEls = {};
  for (const c of P.headerOrder) {
    const row = document.createElement("div");
    row.className = "sizrow" + (c >= P.primaryCount ? " secondary" : "");
    row.innerHTML = '<span class="nm">' + P.colNames[c] + '</span><span class="bar"></span><span class="val"></span>';
    list.appendChild(row); sizeRowEls[c] = row;
  }
}
let sizeRowEls = {};
function buildSolutionChips() {
  const box = $("solutions");
  box.innerHTML = "";
  if (!P.solutions.length) { box.innerHTML = '<span class="stat">no solutions exist for this problem</span>'; return; }
  P.solutions.forEach((sol, k) => {
    const chip = document.createElement("span");
    chip.className = "chip"; chip.dataset.k = k + 1;
    const labels = sol.map(r => P.rowLabels[r]).join(", ");
    chip.textContent = "#" + (k + 1) + ": " + (labels.length > 40 ? labels.slice(0, 40) + "…" : labels);
    chip.title = "rows " + labels;
    chip.onclick = () => { pause(); seek(P.solutionEvent[k + 1]); };
    box.appendChild(chip);
  });
}

// ---------- rendering ----------
function describe(ev) {
  const nm = c => P.colNames[c];
  switch (ev.t) {
    case "enter":    return "── search(" + ev.d + ") ──";
    case "choose":   return "choose column " + nm(ev.c) + "  (S=" + ev.s + ")";
    case "cover":    return "cover " + nm(ev.c) + (ev.c >= P.primaryCount ? "  (secondary)" : "");
    case "uncover":  return "uncover " + nm(ev.c);
    case "select":   return "try row " + P.rowLabels[ev.r] + "  {" + P.rows[ev.r].map(nm).join(" ") + "}";
    case "deselect": return "backtrack — release row " + P.rowLabels[ev.r];
    case "deadend":  return "✗ dead end: column " + nm(ev.c) + " has no active rows";
    case "solution": return "★ solution #" + ev.k + " found";
  }
  return ev.t;
}
function derive() {
  const activeRow = P.rows.map(row => row.every(c => !S.covered.has(c)));
  const sizes = new Array(P.colNames.length).fill(0);
  for (let r = 0; r < P.rows.length; r++)
    if (activeRow[r]) for (const c of P.rows[r]) sizes[c]++;
  const stackRows = new Set(S.stack.map(s => s.r));
  const topRow = S.stack.length ? S.stack[S.stack.length - 1].r : -1;
  return { activeRow, sizes, stackRows, topRow };
}
function applyRowStates() {
  if (!D) D = derive();
  const { activeRow, stackRows, topRow } = D;
  for (const [r, els] of rowEls) {
    const inStack = stackRows.has(r), isTop = topRow === r, dead = !activeRow[r];
    els.label.className = "rowlabel" + (dead ? " removed" : "")
      + (inStack ? " instack" : "") + (isTop ? " current" : "");
    for (let c = 0; c < els.cells.length; c++) {
      const bit = P.rowSets[r].has(c);
      const colDead = S.covered.has(c);
      let cls = "cell";
      if (bit) cls += (dead || colDead) ? " one ghost" : " one";
      if (dead) cls += " rowdead";
      if (colDead) cls += " coldead";
      if (inStack && bit) cls += (dead || colDead) ? " instack ghost" : " instack";
      if (isTop) cls += " current";
      if (els.cells[c].className !== cls) els.cells[c].className = cls;
    }
  }
}
function render() {
  const ev = S.i >= 0 ? P.events[S.i] : null;
  $("stStep").textContent = (S.i + 1) + "/" + P.events.length;
  $("stDepth").textContent = S.depth;
  $("stNodes").textContent = S.nodes.toLocaleString();
  $("stUpdates").textContent = S.updates.toLocaleString();
  $("stSols").textContent = S.found.size;
  $("btnBack").disabled = S.i < 0;
  $("btnFwd").disabled = S.i >= P.events.length - 1;
  const banner = $("banner");
  if (ev && ev.t === "solution") {
    banner.style.display = "block";
    banner.textContent = "★ Solution #" + ev.k + " found at depth " + ev.d +
      " — all primary columns covered exactly once";
  } else banner.style.display = "none";
  D = derive();
  const nC = P.colNames.length;
  const minSize = Math.min(...P.headerOrder.filter(c => !S.covered.has(c)).map(c => D.sizes[c]));
  for (let c = 0; c < nC; c++) {
    const h = colHeadEls[c];
    const covered = S.covered.has(c);
    h.className = "colhead" + (c >= P.primaryCount ? " secondary" : "")
      + (covered ? " covered" : "")
      + (S.curCol === c && !covered ? " current" : "")
      + (ev && ev.t === "deadend" && ev.c === c ? " dead" : "");
    h.querySelector(".s").textContent = covered ? "—" : D.sizes[c];
  }
  applyRowStates();
  const maxS = Math.max(1, ...D.sizes);
  for (const c of P.headerOrder) {
    const row = sizeRowEls[c];
    const covered = S.covered.has(c);
    row.className = "sizrow" + (c >= P.primaryCount ? " secondary" : "")
      + (covered ? " covered" : "") + (S.curCol === c && !covered ? " current" : "");
    row.querySelector(".bar").style.width = covered ? "0" : (100 * D.sizes[c] / maxS) + "%";
    row.querySelector(".val").innerHTML = covered ? "—"
      : D.sizes[c] + (P.heuristic === "S" && !covered && D.sizes[c] === minSize ? '<span class="min">min</span>' : "");
  }
  const st = $("stackList");
  if (!S.stack.length) st.innerHTML = '<span class="stat">empty — no rows chosen yet</span>';
  else st.innerHTML = S.stack.map((s, i) =>
    '<div class="stackitem' + (i === S.stack.length - 1 ? " top" : "") + '"><span class="d">depth ' + s.d + '</span>'
    + P.rowLabels[s.r] + ' <span class="names">{' + P.rows[s.r].map(c => P.colNames[c]).join(" ") + '}</span></div>'
  ).join("");
  renderLog();
  document.querySelectorAll(".chip").forEach(ch =>
    ch.classList.toggle("found", S.found.has(+ch.dataset.k)));
  followCurrent(ev);
  renderBoard();
}
function followCurrent(ev) {
  if (!$("follow").checked || !ev) return;
  if (ev.t !== "select" && ev.t !== "deselect") return;
  const wrap = $("gridWrap");
  const y = HEAD_H + ev.r * ROW_H;
  if (y < wrap.scrollTop + HEAD_H || y + 24 > wrap.scrollTop + wrap.clientHeight)
    wrap.scrollTop = Math.max(0, y - wrap.clientHeight / 2);
}

const LOG_BEFORE = 80, LOG_AFTER = 25;
function renderLog() {
  const log = $("log");
  const lo = Math.max(0, S.i - LOG_BEFORE), hi = Math.min(P.events.length - 1, S.i + LOG_AFTER);
  let html = "";
  if (lo > 0) html += '<div class="logitem" style="color:var(--faint)">… ' + lo + ' earlier events …</div>';
  for (let k = lo; k <= hi; k++) {
    const ev = P.events[k];
    html += '<div class="logitem t-' + ev.t + (k === S.i ? " current" : "") + '" data-k="' + k + '">' + describe(ev) + '</div>';
  }
  if (hi < P.events.length - 1) html += '<div class="logitem" style="color:var(--faint)">… ' + (P.events.length - 1 - hi) + ' later events …</div>';
  log.innerHTML = html;
  const cur = log.querySelector(".current");
  if (cur) cur.scrollIntoView({ block: "nearest" });
}

// ---------- wiring ----------
function init() {
  const sel = $("problemSelect");
  const groups = {};
  DATA.problems.forEach((p, i) => {
    const g = p.group || "Problems";
    if (!groups[g]) {
      groups[g] = document.createElement("optgroup");
      groups[g].label = g;
      sel.appendChild(groups[g]);
    }
    const o = document.createElement("option");
    o.value = i; o.textContent = p.name;
    groups[g].appendChild(o);
  });
  sel.onchange = () => loadProblem(+sel.value);
  document.querySelectorAll("#viewToggle button").forEach(btn =>
    btn.onclick = () => setView(btn.dataset.view));
  $("btnReset").onclick = () => { pause(); seek(-1); };
  $("btnBack").onclick = () => { pause(); stepBack(); };
  $("btnFwd").onclick = () => { pause(); stepFwd(); };
  $("btnPlay").onclick = () => playing ? pause() : play();
  $("btnEnd").onclick = () => { pause(); seek(P.events.length - 1); };
  $("btnNextSol").onclick = () => {
    pause();
    const next = P.events.findIndex((ev, k) => k > S.i && ev.t === "solution");
    if (next >= 0) seek(next);
  };
  $("log").onclick = e => {
    const item = e.target.closest(".logitem[data-k]");
    if (item) { pause(); seek(+item.dataset.k); }
  };
  document.addEventListener("keydown", e => {
    if (e.target.tagName === "SELECT" || e.target.tagName === "INPUT") return;
    if (e.code === "Space") { e.preventDefault(); playing ? pause() : play(); }
    else if (e.code === "ArrowRight") { e.preventDefault(); pause(); stepFwd(); }
    else if (e.code === "ArrowLeft") { e.preventDefault(); pause(); stepBack(); }
    else if (e.code === "Home") { e.preventDefault(); pause(); seek(-1); }
    else if (e.code === "End") { e.preventDefault(); pause(); seek(P.events.length - 1); }
  });
  const hashIdx = parseInt(location.hash.replace("#", ""), 10);
  loadProblem(Number.isInteger(hashIdx) && hashIdx >= 0 && hashIdx < DATA.problems.length ? hashIdx : 0);
}
init();
</script>
</body>
</html>
"""


def build_trace(spec, heuristic):
    prob = build_problem(spec)
    group = ("Example" if spec == "matrix3"
             else "N queens" if spec.startswith("queens")
             else "Scott's pentominoes")
    tracer = Tracer()
    solver = DLX(prob["col_names"], prob["rows"],
                 primary_count=prob["primary_count"],
                 header_order=prob["header_order"],
                 heuristic=heuristic, tracer=tracer)
    stats = solver.solve()
    trace = {
        "name": prob["name"] + ("" if heuristic == "S" else f" [{heuristic} heuristic]"),
        "group": group,
        "colNames": prob["col_names"],
        "primaryCount": prob["primary_count"],
        "headerOrder": prob["header_order"],
        "rowLabels": prob["row_labels"],
        "rows": prob["rows"],
        "heuristic": heuristic,
        "stats": {
            "nodes": stats["nodes"],
            "updates": stats["updates"],
            "n_solutions": len(stats["solutions"]),
        },
        "solutions": stats["solutions"],
        "events": encode_events(tracer.events),
    }
    if prob.get("board"):
        trace["board"] = prob["board"]
    return trace


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--problems", default=",".join(DEFAULT_PROBLEMS),
                    help="comma-separated specs: matrix3 | queens:N | queens:N:ranks | "
                         "pentomino:x23 | pentomino:x24 | pentomino:x33 | pentomino:full")
    ap.add_argument("--heuristic", choices=["S", "first"], default="S")
    ap.add_argument("--out", default="out/dancing-links.html")
    ap.add_argument("--max-events", type=int, default=1_000_000,
                    help="refuse to embed traces larger than this")
    args = ap.parse_args(argv)

    problems = []
    for spec in args.problems.split(","):
        spec = spec.strip()
        if not spec:
            continue
        trace = build_trace(spec, args.heuristic)
        n = len(trace["events"])
        print(f"{spec}: {n:,} events, {trace['stats']['updates']:,} updates, "
              f"{trace['stats']['n_solutions']:,} solutions")
        if n > args.max_events:
            raise SystemExit(
                f"trace for {spec!r} has {n:,} events (> --max-events "
                f"{args.max_events:,}); pick a smaller problem or raise the limit")
        problems.append(trace)

    data = json.dumps({"problems": problems}, separators=(",", ":"))
    html = HTML_TEMPLATE.replace("/*__DATA__*/", data)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w") as f:
        f.write(html)
    size = os.path.getsize(args.out)
    print(f"wrote {args.out} ({size / 1e6:.2f} MB, {len(problems)} problem(s))")


if __name__ == "__main__":
    main()
