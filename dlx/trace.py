"""Event tracing: run a problem and produce the compact JSON payload shared by
the webapp API (/api/trace) and the `dlx --trace` CLI output.

The payload contains everything the visualizer needs: problem metadata
(columns, rows, board geometry), stats, solutions, and the event trace in
compact array encoding (decoded by webapp/static/player.js).
"""

from dlx.core import DLX, Tracer
from dlx.problems import build_problem

EVENT_TYPES = ["enter", "choose", "cover", "uncover",
               "select", "deselect", "deadend", "solution"]


def problem_group(spec):
    """Menu group for a problem spec (used by the playground dropdown)."""
    if spec == "matrix3":
        return "Example"
    if spec.startswith("queens"):
        return "N queens"
    if spec.startswith("pentomino"):
        return "Scott's pentominoes"
    return "Problems"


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


def run_trace(spec, heuristic="S", collect_events=True):
    """Solve a problem and return the full visualizer payload.

    spec        problem spec (matrix3 | queens:N | queens:N:ranks |
                pentomino:x23|x24|x33|full)
    heuristic   "S" (minimum-size column) or "first" (leftmost)
    collect_events  record the event trace (disable for stats-only runs)
    """
    prob = build_problem(spec)
    tracer = Tracer() if collect_events else None
    solver = DLX(prob["col_names"], prob["rows"],
                 primary_count=prob["primary_count"],
                 header_order=prob["header_order"],
                 heuristic=heuristic, tracer=tracer)
    stats = solver.solve()
    payload = {
        "spec": spec,
        "name": prob["name"],
        "group": problem_group(spec),
        "heuristic": heuristic,
        "colNames": prob["col_names"],
        "primaryCount": prob["primary_count"],
        "headerOrder": prob["header_order"],
        "rowLabels": prob["row_labels"],
        "rows": prob["rows"],
        "stats": {
            "nodes": stats["nodes"],
            "updates": stats["updates"],
            "level_updates": stats["level_updates"],
            "n_solutions": len(stats["solutions"]),
        },
        "solutions": stats["solutions"],
        "solution_prints": stats["solution_prints"],
    }
    if collect_events:
        payload["events"] = encode_events(tracer.events)
    if prob.get("board"):
        payload["board"] = prob["board"]
    return payload


def problem_metadata(spec):
    """Lightweight metadata for /api/problems (builds the matrix but does
    not solve, so the scenario list stays fast)."""
    prob = build_problem(spec)
    return {
        "spec": spec,
        "name": prob["name"],
        "group": problem_group(spec),
        "hasBoard": bool(prob.get("board")),
    }
