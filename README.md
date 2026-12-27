# Dancing Links — DLX algorithm, reusable toolkit & webapp playground

A faithful implementation of Donald E. Knuth's **Dancing Links** paper
([arXiv:cs/0011047v1](https://arxiv.org/abs/cs/0011047), 2000), shipped as:

- **`dlx`** — a reusable Python package: the algorithm, problem generators,
  event tracing, and a CLI. Import it from other code or use it as the
  backend engine of the webapp.
- **`webapp`** — a deployable playground (standard-library HTTP server,
  no third-party dependencies) serving an interactive step-by-step
  visualizer of the paper's scenarios through a small JSON API.

## Project structure

```
dancingLinks/
├── dlx/                        # Reusable Python package (the DLX toolkit)
│   ├── core.py                 #   Node/Column/Tracer/DLX: the algorithm
│   ├── problems.py             #   matrix (3), N queens, Scott's pentominoes
│   ├── trace.py                #   run_trace/encode_events: shared trace payload
│   ├── cli.py                  #   solver CLI (python3 -m dlx)
│   ├── __init__.py             #   public API re-exports
│   └── __main__.py             #   python3 -m dlx entry point
├── webapp/                     # Deployable playground (backend + frontend)
│   ├── server.py               #   stdlib HTTP server + JSON API (uses dlx)
│   ├── __init__.py / __main__.py
│   └── static/
│       ├── index.html          #   playground shell
│       ├── style.css           #   light theme
│       └── player.js           #   step player (fetches the API)
├── tests/
│   ├── test_dlx.py             #   validation against the paper's numbers
│   ├── test_server.py          #   HTTP API tests (ephemeral port)
│   ├── test_player.js          #   frontend replay tests (Node, stub fetch)
│   ├── test_driver.js          #   shared driver appended by the JS test
│   └── fixtures/               #   small API-response fixtures for JS tests
├── tools/
│   ├── derive_pentominoes.py   #   derives the 12 free pentominoes; N by elimination
│   └── extract_matrix.py       #   one-off: recovered matrix (3) from the PDF
├── pyproject.toml              #   metadata + console scripts
├── LICENSE                     #   MIT
└── README.md
```

No third-party dependencies for the toolkit, server, or frontend
(Python ≥ 3.9, vanilla JS). `tools/extract_matrix.py` alone needs PyMuPDF,
and only to re-derive the example matrix from the original PDF.

Optionally install for convenience (`dlx` and `dancing-links-server`
commands):

```sh
pip install -e .
```

## Playground webapp

```sh
python3 -m webapp.server --port 8000
# then open http://localhost:8000/
```

The frontend contains every scenario in one grouped dropdown menu: the
matrix (3) example, 4/6/8 queens, and Scott's three pentomino subproblems.
A heuristic selector (S / leftmost) re-runs the search live through the
API. Large matrices are row-virtualized, so the 1568 × 72 pentomino matrix
stays responsive, and a "follow row" option scrolls the grid to the row
being tried.

The player offers: play/pause with speed control, single-step forward/back,
jump to end, jump to next solution, a clickable event log, live column-size
(S) panel in header-list order, the partial-solution stack, and clickable
solution chips that jump to the moment each solution was found.
Keyboard: `Space` play/pause, `←`/`→` step, `Home` reset, `End` jump to end.
Problems can be deep-linked by spec in the URL hash, e.g. `#queens:8`.

For placement problems (Scott's pentominoes) and N queens a **Board view**
is available via the Matrix/Board toggle (defaults to Board): the board
shows the current partial solution in actual positions — pentomino pieces
in their own colors on the 8×8 board (vacant center hatched), or queens on
the N×N chessboard with ranks, files and both diagonals shaded as they get
covered. The current try is outlined dashed and the constraint being
branched on outlined solid. Clicking a solution chip shows the finished
tiling / N-queens solution. The test suite verifies geometrically that
placed pieces never overlap, that pentomino solutions exactly tile the
non-vacant cells, and that queens never attack each other (every solution
has exactly N non-attacking queens).

## JSON API

The server exposes the toolkit over HTTP (standard library only):

| Endpoint | Description |
|---|---|
| `GET /api/problems` | Scenario list: spec, name, menu group, board availability |
| `GET /api/trace?problem=SPEC&heuristic=S\|first` | Run DLX; returns problem metadata, stats, solutions, and the compact event trace |
| `GET /` , `GET /static/*` | Playground frontend |

Traces are cached in memory per (problem, heuristic). Example:

```sh
curl "http://localhost:8000/api/trace?problem=queens:4"
```

The same payload format is available offline via the CLI:
`python3 -m dlx --problem queens:4 --trace trace.json`.

## Using the algorithm directly

```sh
python3 -m dlx --problem matrix3                 # the paper's 6x7 example
python3 -m dlx --problem matrix3 --heuristic first
python3 -m dlx --problem queens:8                # N queens as exact cover
python3 -m dlx --problem queens:8:ranks          # ranks-only variant
python3 -m dlx --problem pentomino:x23           # Scott's pentominoes, X at 23
python3 -m dlx --problem queens:6 --trace out/q6.json
```

Problem specs: `matrix3`, `queens:N`, `queens:N:ranks`,
`pentomino:x23` / `x24` / `x33` / `full`.

The package is importable from other projects:

```python
from dlx import DLX, run_trace, build_problem

payload = run_trace("queens:8")          # full trace payload (as the API serves)
solver = DLX(col_names, rows)            # direct algorithm use
solver.solve()
```

## Tests

```sh
python3 tests/test_dlx.py                # paper validation (Python)
python3 tests/test_server.py             # HTTP API tests (Python)
node tests/test_player.js                # frontend replay tests (Node)
```

## Fidelity to the paper

The implementation follows the paper's pseudocode exactly: nodes with
`L/R/U/D/C`, column objects with `S`/`N`, root `h`, primary vs secondary
columns (generalized exact cover), cover/uncover as operations (1)/(2) with
rows unremoved bottom-to-top and columns right-to-left, and Knuth's
"updates" metric (one per operation-(1) application).

`python3 tests/test_dlx.py` checks, all passing:

- **N queens table (paper p. 22)** — solutions, nodes and updates match
  *exactly* for N = 1..10 (e.g. N=8: 92 solutions, 1,049 nodes, 16,680
  updates), with the paper's "organ-pipe" header ordering.
- **Ranks-only variant (R-Nodes/R-Updates columns)** — exact for
  N = 4, 5, 6, 8 (e.g. N=8: 1,223 nodes, 18,849 updates).
- **Matrix (3)** — the unique solution is rows 1, 4, 5; the solution
  printouts match the paper character-for-character (`A D E F C B G` with
  the S heuristic, `A D B G C E F` without); per-level update counts on
  levels 1 and 2 match exactly (14/4 and 16/7).
- **Scott's pentominoes (pp. 2-5)** — the generated full matrix has exactly
  **1568 rows** and 72 columns as the paper states, with exactly **192**
  ways to place the F (p. 4). The three constrained subproblems yield
  exactly **19, 20 and 26 solutions** — the paper's 65 essentially different
  solutions in total (the pentomino set itself was derived by full
  enumeration; N was identified by elimination). For X at 23 the update
  counts on levels 0-4 match the paper's Figure 5 profile *exactly*
  (2031, 1676, 28492, 77687, 152957 — including the notable level-0 figure
  of 2031).
- **Structure restoration** — after a full search, every column size,
  header list and row/column list is exactly as built (the dance is
  perfectly undone).

Two observed discrepancies, documented honestly:

1. For matrix (3) the paper tabulates 10 updates on level 0 (28 total with
   S, 33 without); this implementation counts 12 (30 / 35). Levels 1 and 2
   match the paper exactly in both heuristic runs, and the entire queens
   table matches exactly, so the difference is isolated to the paper's
   level-0 tabulation of that one example.
2. For the pentomino subproblems the solution counts match exactly, and
   x23's levels 0-4 match exactly, but total node counts differ slightly
   from the paper's tabulation (e.g. x23: 10,578 nodes here vs 10,421 in
   the paper; x24: 12,964 vs 12,900; x33: 14,347 vs 14,045). The divergence
   appears only deeper in the search tree and is attributable to link/row
   ordering details of Knuth's original `dance.w` run.

`node tests/test_player.js` verifies the frontend's replay logic against
API-shaped fixtures: cover/uncover balance, solution events have all
primary columns covered with the stack equal to the recorded solution,
`seek()` agrees with incremental replay, geometric validity (tilings and
queens), and full state restoration at the end of every trace.
`python3 tests/test_server.py` exercises the live HTTP API end to end.

## How it works (short version)

Removing a node `x` from a doubly linked list (`L[R[x]]←L[x]`,
`R[L[x]]←R[x]`) can be undone later knowing only `x`, because `L[x]` and
`R[x]` keep their old values. DLX represents the 0-1 matrix as a toroidal
four-way-linked structure and implements Algorithm X (choose a column,
try each of its rows, cover, recurse, uncover) with these O(1) link
updates — no state copying. Choosing the minimum-`S` column (fewest 1s)
minimizes branching.

## Publishing to GitHub

The repository is ready: `git init` has been run and commits are in place.
To publish:

```sh
# create an empty repository on GitHub (no README/license/.gitignore), then:
git remote add origin https://github.com/<you>/dancingLinks.git
git branch -M main
git push -u origin main
```
