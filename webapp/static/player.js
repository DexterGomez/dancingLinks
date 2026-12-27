"use strict";
const TYPES = ["enter","choose","cover","uncover","select","deselect","deadend","solution"];

let P = null;
let PROBLEMS = [];                 // scenario metadata from /api/problems
let currentSpec = null, currentHeuristic = "S";
let S = { i: -1, covered: new Set(), stack: [], curCol: -1, depth: 0,
          nodes: 0, updates: 0, found: new Set() };
let D = null, timer = null, playing = false;
const $ = id => document.getElementById(id);

function showMessage(text, kind) {
  const banner = $("banner");
  banner.style.display = "block";
  if (kind === "error") { banner.style.background = "#fbe3e3"; banner.style.color = "var(--red)"; }
  else if (kind === "info") { banner.style.background = "var(--panel2)"; banner.style.color = "var(--dim)"; }
  else { banner.style.background = ""; banner.style.color = ""; }
  banner.textContent = text;
}
function hideMessage() { $("banner").style.display = "none"; }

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
async function loadProblem(spec, heuristic) {
  pause();
  showMessage("Loading trace…", "info");
  try {
    const res = await fetch("/api/trace?problem=" + encodeURIComponent(spec)
      + "&heuristic=" + encodeURIComponent(heuristic || "S"));
    if (!res.ok) throw new Error("HTTP " + res.status);
    P = await res.json();
  } catch (e) {
    showMessage("Error loading problem: " + e.message, "error");
    return;
  }
  currentSpec = spec;
  currentHeuristic = P.heuristic || heuristic || "S";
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
  history.replaceState(null, "", "#" + encodeURIComponent(spec));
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
  if (ev && ev.t === "solution")
    showMessage("★ Solution #" + ev.k + " found at depth " + ev.d +
      " — all primary columns covered exactly once", "solution");
  else hideMessage();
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
async function init() {
  const sel = $("problemSelect");
  sel.onchange = () => loadProblem(sel.value, $("heuristicSelect").value);
  $("heuristicSelect").onchange = () => loadProblem(currentSpec, $("heuristicSelect").value);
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

  try {
    const res = await fetch("/api/problems");
    if (!res.ok) throw new Error("HTTP " + res.status);
    PROBLEMS = (await res.json()).problems;
  } catch (e) {
    showMessage("Error loading problem list: " + e.message, "error");
    return;
  }
  sel.innerHTML = "";
  const groups = {};
  PROBLEMS.forEach(p => {
    const g = p.group || "Problems";
    if (!groups[g]) {
      groups[g] = document.createElement("optgroup");
      groups[g].label = g;
      sel.appendChild(groups[g]);
    }
    const o = document.createElement("option");
    o.value = p.spec; o.textContent = p.name;
    groups[g].appendChild(o);
  });
  const hashSpec = decodeURIComponent(location.hash.replace("#", ""));
  const initial = PROBLEMS.find(p => p.spec === hashSpec) || PROBLEMS[0];
  $("heuristicSelect").value = "S";
  await loadProblem(initial.spec, "S");
}
if (typeof window !== "undefined") init();
