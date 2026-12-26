"""Dancing Links — a faithful implementation of Donald E. Knuth's DLX
algorithm (arXiv:cs/0011047v1) with an interactive step-by-step visualizer.

Public API:
    DLX, Node, Column, Tracer          — the algorithm (dlx.core)
    build_problem and problem makers   — matrix (3), N queens, pentominoes
                                         (dlx.problems)

Command line:
    python3 -m dlx --problem queens:8          # solve
    python3 -m dlx.visualize --out out/dancing-links.html   # visualizer
or, after `pip install -e .`:  dlx ...  /  dlx-visualize ...
"""

from dlx.core import Column, DLX, Node, Tracer
from dlx.problems import (
    build_problem,
    matrix3_problem,
    organ_pipe_indices,
    pentomino_orientations,
    queens_problem,
    scott_pentomino_matrix,
    scott_pentomino_problem,
)

__version__ = "0.1.0"

__all__ = [
    "Node", "Column", "Tracer", "DLX",
    "build_problem", "matrix3_problem", "organ_pipe_indices",
    "pentomino_orientations", "queens_problem",
    "scott_pentomino_matrix", "scott_pentomino_problem",
]
