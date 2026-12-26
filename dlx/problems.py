"""Problem generators: the paper's matrix (3), N queens as generalized
exact cover, and Scott's pentominoes (with board metadata for the
visualizer).  build_problem() parses CLI problem specs.
"""


# ---------------------------------------------------------------------------
# Problems from the paper
# ---------------------------------------------------------------------------

def matrix3_problem():
    """The 6x7 example matrix (3) of the paper (p. 2), columns A..G.

    Extracted from the PDF by coordinate clustering (see
    extract_matrix.py) and verified against Figure 2 (column sizes
    2,2,2,3,2,2,3), the reduced matrix (4) on p. 7, and the solution
    printouts on p. 8.
    """
    cols = list("ABCDEFG")
    rows = [
        [2, 4, 5],     # r1: C E F
        [0, 3, 6],     # r2: A D G
        [1, 2, 5],     # r3: B C F
        [0, 3],        # r4: A D
        [1, 6],        # r5: B G
        [3, 4, 6],     # r6: D E G
    ]
    row_labels = [f"r{i+1}" for i in range(6)]
    return {
        "name": "Matrix (3) — the paper's 6×7 example",
        "col_names": cols,
        "rows": rows,
        "row_labels": row_labels,
        "primary_count": 7,
        "header_order": list(range(7)),
    }


def organ_pipe_indices(n):
    """The 'organ pipe ordering' of the paper (p. 21): middle first, then
    alternating outward — for n=8: 4 3 5 2 6 1 7 0."""
    order = []
    c = n // 2
    order.append(c)
    d = 1
    while c - d >= 0 or c + d < n:
        if c - d >= 0:
            order.append(c - d)
        if c + d < n:
            order.append(c + d)
        d += 1
    return order


def queens_problem(n, ranks_only=False, order="organpipe"):
    """The N queens problem as a generalized exact cover problem (p. 20).

    Primary columns: ranks R0..R(n-1) and files F0..F(n-1) (with
    ranks_only=True, only the ranks are primary and the files become
    secondary, reducing DLX to the usual rank-branching procedure).
    Secondary columns: diagonals A_k and reverse diagonals B_k, omitting
    A0, A(2n-2), B0, B(2n-2) which arise in only one row each.
    Row (i, j) is  R_i F_j A_(i+j) B_(n-1-i+j).
    """
    names = [f"R{i}" for i in range(n)] + [f"F{j}" for j in range(n)]
    # secondary: A_1..A_(2n-3), B_1..B_(2n-3)
    sec_a = [f"A{k}" for k in range(1, 2 * n - 2)]
    sec_b = [f"B{k}" for k in range(1, 2 * n - 2)]
    all_names = names + sec_a + sec_b
    idx = {name: i for i, name in enumerate(all_names)}

    rows = []
    row_labels = []
    for i in range(n):
        for j in range(n):
            row = [idx[f"R{i}"], idx[f"F{j}"]]
            a, b = i + j, n - 1 - i + j
            if f"A{a}" in idx:
                row.append(idx[f"A{a}"])
            if f"B{b}" in idx:
                row.append(idx[f"B{b}"])
            rows.append(row)
            row_labels.append(f"({i},{j})")

    primary_count = n if ranks_only else 2 * n
    if order == "organpipe":
        pipe = organ_pipe_indices(n)
        if ranks_only:
            header_order = pipe
        else:
            header_order = []
            for p in pipe:
                header_order.append(p)          # R_p
                header_order.append(n + p)      # F_p
    else:
        header_order = list(range(primary_count))

    kind = "ranks primary, files secondary" if ranks_only else "ranks and files primary"
    return {
        "name": f"{n} queens ({kind}, {order} header order)",
        "col_names": all_names,
        "rows": rows,
        "row_labels": row_labels,
        "primary_count": primary_count,
        "header_order": header_order,
        # Board metadata for the visualizer's geometric view.  Row index
        # i*n+j is the queen placement (i, j); columns describes every
        # column as a constraint type so the player can highlight ranks,
        # files and diagonals on the board.
        "board": {
            "kind": "queens",
            "size": n,
            "vacant": [],
            "placements": [[i, j] for i in range(n) for j in range(n)],
            "columns": ([["R", i] for i in range(n)]
                        + [["F", j] for j in range(n)]
                        + [["A", k] for k in range(1, 2 * n - 2)]
                        + [["B", k] for k in range(1, 2 * n - 2)]),
        },
    }


# ---------------------------------------------------------------------------
# Scott's pentomino problem (paper pp. 2-5)
# ---------------------------------------------------------------------------

# The 12 free pentominoes as base shapes.  N was derived by elimination from
# the full enumeration of free pentominoes (see derive_pentominoes.py):
# 63 fixed pentominoes, 12 free ones, and this is the only shape not among
# the other eleven.  Orientation counts come out standard:
# F8 I2 L8 P8 N8 T4 U4 V4 W4 X1 Y8 Z4 (18 one-sided pentominoes, as the
# paper notes on p. 16).
_PENT_BASE = {
    "F": {(0, 1), (0, 2), (1, 0), (1, 1), (2, 1)},
    "I": {(0, 0), (0, 1), (0, 2), (0, 3), (0, 4)},
    "L": {(0, 0), (1, 0), (2, 0), (3, 0), (3, 1)},
    "P": {(0, 0), (0, 1), (1, 0), (1, 1), (2, 0)},
    "N": {(0, 1), (1, 1), (2, 0), (2, 1), (3, 0)},
    "T": {(0, 0), (0, 1), (0, 2), (1, 1), (2, 1)},
    "U": {(0, 0), (0, 2), (1, 0), (1, 1), (1, 2)},
    "V": {(0, 0), (1, 0), (2, 0), (2, 1), (2, 2)},
    "W": {(0, 0), (1, 0), (1, 1), (2, 1), (2, 2)},
    "X": {(0, 1), (1, 0), (1, 1), (1, 2), (2, 1)},
    "Y": {(0, 0), (0, 1), (0, 2), (0, 3), (1, 1)},
    "Z": {(0, 0), (0, 1), (1, 1), (2, 1), (2, 2)},
}
GOLOMB_ORDER = ["F", "I", "L", "P", "N", "T", "U", "V", "W", "X", "Y", "Z"]

BOARD_N = 8
# The center four squares left vacant: cells 44, 45, 54, 55 (rank,file).
VACANT = {(3, 3), (3, 4), (4, 3), (4, 4)}

# Scott's three essentially different X positions (paper p. 4), as
# 0-indexed (rank, file) of the X center: 23 -> (1,2), 24 -> (1,3), 33 -> (2,2).
SCOTT_X_CENTERS = {"x23": (1, 2), "x24": (1, 3), "x33": (2, 2)}


def _normalize(cells):
    mr = min(r for r, c in cells)
    mc = min(c for r, c in cells)
    return frozenset((r - mr, c - mc) for r, c in cells)


def _rotate90(cells):
    return frozenset((c, -r) for r, c in cells)


def _mirror(cells):
    return frozenset((r, -c) for r, c in cells)


def pentomino_orientations(cells):
    """All distinct orientations of a piece as (cells, chirality) pairs.
    chirality 0 = rotations of the base shape ("not turned over"),
    chirality 1 = rotations of its mirror image.  Achiral pieces collapse
    to chirality 0 only."""
    result = []
    seen = set()
    for chirality in (0, 1):
        cur = cells if chirality == 0 else _mirror(cells)
        for _ in range(4):
            norm = _normalize(cur)
            key = tuple(sorted(norm))
            if key not in seen:
                seen.add(key)
                result.append((norm, chirality))
            cur = _rotate90(cur)
    return result


def scott_pentomino_matrix():
    """Build the full exact-cover matrix of Scott's problem (paper p. 3):
    72 columns (12 piece columns F..Z in Golomb's order, then the 60 cell
    columns of the 8x8 board minus its center four squares) and exactly
    1568 rows, one per possible placement of a pentomino.

    Returns (col_names, rows, meta); meta[r] = (piece, chirality, offset)
    with offset the (r0, c0) placement of the orientation's bounding box.
    """
    board_cells = [(r, c) for r in range(BOARD_N) for c in range(BOARD_N)
                   if (r, c) not in VACANT]
    cell_col = {cell: 12 + i for i, cell in enumerate(board_cells)}
    col_names = GOLOMB_ORDER + [
        f"{r+1}{c+1}" for r, c in board_cells
    ]
    rows = []
    meta = []
    for piece in GOLOMB_ORDER:
        p_col = GOLOMB_ORDER.index(piece)
        for orient, chirality in pentomino_orientations(_PENT_BASE[piece]):
            h = max(r for r, c in orient) + 1
            w = max(c for r, c in orient) + 1
            for r0 in range(BOARD_N - h + 1):
                for c0 in range(BOARD_N - w + 1):
                    placed = {(r0 + dr, c0 + dc) for dr, dc in orient}
                    if not all(cell in cell_col for cell in placed):
                        continue
                    row = [p_col] + [cell_col[cell] for cell in sorted(placed)]
                    rows.append(row)
                    meta.append((piece, chirality, (r0, c0)))
    return col_names, rows, meta


def scott_pentomino_problem(variant="x23"):
    """One of the three independent subproblems of the paper (p. 4),
    obtained by constraining piece X to one of its three essentially
    different positions; for X at 33 the P pentomino is also restricted
    to its four unflipped orientations.

    The constraint is encoded by filtering rows, which is equivalent to
    fixing the placement: column X is left with exactly one row, so any
    exact cover must use it.

    variant: "x23" (19 solutions), "x24" (20), "x33" (26, P not flipped),
    or "full" (the unconstrained 1568-row matrix).
    """
    col_names, rows, meta = scott_pentomino_matrix()
    if variant == "full":
        kept = list(range(len(rows)))
        name = "Scott's pentominoes, full 8x8-minus-center matrix"
    else:
        target = SCOTT_X_CENTERS[variant]
        kept = []
        for r, (piece, chirality, (r0, c0)) in enumerate(meta):
            if piece == "X":
                # The X orientation's bounding-box origin is its center
                # minus (1,1): center = (r0+1, c0+1).
                if (r0 + 1, c0 + 1) != target:
                    continue
            if variant == "x33" and piece == "P" and chirality != 0:
                continue
            kept.append(r)
        names = {"x23": "X at 23", "x24": "X at 24",
                 "x33": "X at 33, P not flipped"}
        name = f"Scott's pentominoes (8x8 minus center), {names[variant]}"

    rows = [rows[r] for r in kept]
    labels = []
    for r in kept:
        piece, chirality, (r0, c0) = meta[r]
        if piece == "X":
            labels.append(f"X@{r0 + 2}{c0 + 2}")  # center, 1-indexed
        else:
            labels.append(f"{piece}@{r0 + 1}{c0 + 1}")

    # Board metadata for the visualizer's geometric view: cellCoords[i] is
    # the (rank, file) of cell column 12+i (0-indexed), matching the column
    # order built in scott_pentomino_matrix().
    board_cells = [(r, c) for r in range(BOARD_N) for c in range(BOARD_N)
                   if (r, c) not in VACANT]
    return {
        "name": name,
        "col_names": col_names,
        "rows": rows,
        "row_labels": labels,
        "primary_count": len(col_names),
        "header_order": list(range(len(col_names))),
        "board": {
            "kind": "tiling",
            "size": BOARD_N,
            "vacant": sorted([list(v) for v in VACANT]),
            "cellCoords": [[r, c] for r, c in board_cells],
        },
    }


def build_problem(spec):
    """Parse a problem spec like 'matrix3', 'queens:8', 'queens:8:ranks'
    or 'pentomino:x23' (also x24, x33, full)."""
    parts = spec.split(":")
    if parts[0] == "matrix3":
        return matrix3_problem()
    if parts[0] == "queens":
        n = int(parts[1])
        ranks_only = len(parts) > 2 and parts[2] == "ranks"
        return queens_problem(n, ranks_only=ranks_only)
    if parts[0] == "pentomino":
        return scott_pentomino_problem(parts[1] if len(parts) > 1 else "x23")
    raise ValueError(f"unknown problem spec: {spec!r}")
