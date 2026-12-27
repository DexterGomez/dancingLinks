"""Dancing Links — a faithful implementation of Donald E. Knuth's DLX
algorithm (arXiv:cs/0011047v1) with an interactive step-by-step visualizer.

Public API:
    DLX, Node, Column, Tracer          — the algorithm (dlx.core)
    build_problem and problem makers   — matrix (3), N queens, pentominoes
                                         (dlx.problems)

Command line:
    python3 -m dlx --problem queens:8          # solve
    python3 -m dlx --problem queens:8 --trace out/q8.json
webapp (deployable playground + JSON API):
    python3 -m webapp.server --port 8000       # then open http://localhost:8000
or, after `pip install -e .`:  dlx ...  /  dancing-links-server ...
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
from dlx.trace import (
    encode_events,
    problem_group,
    problem_metadata,
    run_trace,
)

__version__ = "0.1.0"

__all__ = [
    "Node", "Column", "Tracer", "DLX",
    "build_problem", "matrix3_problem", "organ_pipe_indices",
    "pentomino_orientations", "queens_problem",
    "scott_pentomino_matrix", "scott_pentomino_problem",
    "encode_events", "problem_group", "problem_metadata", "run_trace",
]
