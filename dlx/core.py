"""Core dancing-links data structure and Algorithm X (DLX).

Nodes with L/R/U/D/C fields, column objects with S/N, cover/uncover
as operations (1)/(2), and the recursive search(k) procedure.
See dlx/problems.py for problem generators and dlx/cli.py for the CLI.
"""


class Node:
    """A data object: one '1' of the matrix.  Fields exactly as in the paper."""

    __slots__ = ("L", "R", "U", "D", "C")

    def __init__(self):
        self.L = self.R = self.U = self.D = self
        self.C = None  # column object at the head of this node's column


class Column(Node):
    """A column object: list header plus S (size) and N (name)."""

    __slots__ = ("S", "N")

    def __init__(self, name):
        super().__init__()
        self.S = 0
        self.N = name
        self.C = self


class Tracer:
    """Records every algorithmic step as a compact event dict.

    Event schema (short keys keep embedded traces small):
      t    type: enter | choose | cover | uncover | select | deselect
           | deadend | solution
      d    depth (search level k)
      c    column index   (choose / cover / uncover / deadend)
      r    row index      (select / deselect)
      s    S value of the chosen column at choose time
      k    solution number (solution)
      u    running update count after this event
      n    running node count after this event
    """

    def __init__(self):
        self.events = []

    def emit(self, t, d, u, n, **kw):
        ev = {"t": t, "d": d, "u": u, "n": n}
        ev.update(kw)
        self.events.append(ev)


class DLX:
    """Algorithm X with dancing links (algorithm DLX in the paper)."""

    def __init__(self, col_names, rows, primary_count=None,
                 header_order=None, heuristic="S", tracer=None):
        """Build the toroidal four-way-linked representation.

        col_names     list of column names; columns [0, primary_count)
                      are primary, the rest secondary (generalized cover).
        rows          list of rows; each row is a list of column indices
                      where the matrix has a 1.
        primary_count defaults to all columns primary.
        header_order  initial order of primary columns in the header list
                      (list of column indices); defaults to natural order.
                      The order affects tie-breaking in column choice.
        heuristic     "S" (minimum-size column) or "first" (leftmost).
        """
        self.col_names = list(col_names)
        self.n_cols = len(col_names)
        self.primary_count = (self.n_cols if primary_count is None
                              else primary_count)
        self.rows = [list(r) for r in rows]
        self.heuristic = heuristic
        self.tracer = tracer

        # Column objects and the root h.
        self.root = Column("h")
        self.cols = [Column(name) for name in self.col_names]
        self.col_index = {id(c): i for i, c in enumerate(self.cols)}

        # Header list: primary columns only, in header_order.
        if header_order is None:
            header_order = list(range(self.primary_count))
        self.header_order = list(header_order)
        headers = [self.cols[i] for i in self.header_order]
        for a, b in zip(headers, headers[1:] + headers[:1]):
            a.R = b
            b.L = a
        # Secondary column headers point to themselves (paper, p. 19).
        for c in self.cols[self.primary_count:]:
            c.L = c.R = c
        self.root.R = headers[0] if headers else self.root
        self.root.L = headers[-1] if headers else self.root
        if headers:
            headers[0].L = self.root
            headers[-1].R = self.root

        # Row nodes: link horizontally (circular) and append vertically
        # to each column list (below the last element, above the header).
        self.row_of = {}          # id(node) -> row index (for tracing)
        self.node_row = []        # row index -> its first node
        for r_idx, row in enumerate(self.rows):
            nodes = [Node() for _ in row]
            for a, b in zip(nodes, nodes[1:] + nodes[:1]):
                a.R = b
                b.L = a
            for node, c_idx in zip(nodes, row):
                col = self.cols[c_idx]
                node.C = col
                # append at the bottom of the column's circular list
                node.D = col
                node.U = col.U
                col.U.D = node
                col.U = node
                col.S += 1
                self.row_of[id(node)] = r_idx
            self.node_row.append(nodes[0])

        # Search state.
        self.O = [None] * (len(self.rows) + 1)   # O[k] = row node chosen at depth k
        self.solutions = []      # list of solutions, each a list of row indices
        self.solution_prints = []  # the paper's printed form of each solution
        self.nodes = 0           # number of search() calls
        self.updates = 0         # number of operation-(1) applications
        self.level_updates = {}  # depth -> updates performed at that depth
        self.depth = 0

    # -- the dance steps ---------------------------------------------------

    def cover(self, c):
        """Cover column c: remove it from the header list and remove all
        rows in c's list from the other columns they occupy."""
        tr = self.tracer
        # Remove c from the header list — one update.
        c.R.L = c.L
        c.L.R = c.R
        self._count_update()
        # Remove each row i in c's list from its other columns.
        i = c.D
        while i is not c:
            j = i.R
            while j is not i:
                j.D.U = j.U
                j.U.D = j.D
                j.C.S -= 1
                self._count_update()
                j = j.R
            i = i.D
        if tr:
            tr.emit("cover", self.depth, self.updates, self.nodes,
                    c=self.col_index[id(c)])

    def uncover(self, c):
        """Uncover column c: the exact reverse of cover, using the fact
        that operation (2) undoes operation (1).  Rows are unremoved
        bottom-to-top and columns right-to-left."""
        i = c.U
        while i is not c:
            j = i.L
            while j is not i:
                j.C.S += 1
                j.D.U = j
                j.U.D = j
                j = j.L
            i = i.U
        c.R.L = c
        c.L.R = c
        if self.tracer:
            self.tracer.emit("uncover", self.depth, self.updates, self.nodes,
                             c=self.col_index[id(c)])

    def _count_update(self):
        self.updates += 1
        self.level_updates[self.depth] = self.level_updates.get(self.depth, 0) + 1

    # -- Algorithm X --------------------------------------------------------

    def choose_column(self):
        """Choose a column object c: leftmost, or minimum-S (S heuristic)."""
        if self.heuristic == "first":
            return self.root.R
        s = float("inf")
        c = None
        j = self.root.R
        while j is not self.root:
            if j.S < s:
                c = j
                s = j.S
            j = j.R
        return c

    def search(self, k):
        """The recursive procedure search(k) from the paper (p. 5)."""
        tr = self.tracer
        self.nodes += 1
        self.depth = k
        if tr:
            tr.emit("enter", k, self.updates, self.nodes)

        if self.root.R is self.root:
            # All primary columns covered: print the current solution.
            sol = [self.row_of[id(self.O[i])] for i in range(k)]
            self.solutions.append(sol)
            self.solution_prints.append(self._print_solution(k))
            if tr:
                tr.emit("solution", k, self.updates, self.nodes,
                        k=len(self.solutions))
            return

        c = self.choose_column()
        if tr:
            tr.emit("choose", k, self.updates, self.nodes,
                    c=self.col_index[id(c)], s=c.S)
        self.cover(c)

        r = c.D
        if r is c and tr:
            tr.emit("deadend", k, self.updates, self.nodes,
                    c=self.col_index[id(c)])
        while r is not c:
            self.O[k] = r
            if tr:
                tr.emit("select", k, self.updates, self.nodes,
                        r=self.row_of[id(r)])
            j = r.R
            while j is not r:
                self.cover(j.C)
                j = j.R
            self.search(k + 1)
            self.depth = k  # restore after recursion
            r = self.O[k]
            j = r.L
            while j is not r:
                self.uncover(j.C)
                j = j.L
            if tr:
                tr.emit("deselect", k, self.updates, self.nodes,
                        r=self.row_of[id(r)])
            r = r.D

        self.uncover(c)

    def _print_solution(self, k):
        """Print the solution exactly as the paper does: for each chosen
        row, print N[C[O]], N[C[R[O]]], ... walking the row circularly
        starting from the node on which branching was done."""
        parts = []
        for i in range(k):
            o = self.O[i]
            names = []
            j = o
            while True:
                names.append(j.C.N)
                j = j.R
                if j is o:
                    break
            parts.append(" ".join(names))
        return " / ".join(parts)

    # -- driver -------------------------------------------------------------

    def solve(self):
        self.search(0)
        return {
            "nodes": self.nodes,
            "updates": self.updates,
            "level_updates": dict(sorted(self.level_updates.items())),
            "solutions": self.solutions,
            "solution_prints": self.solution_prints,
        }
