"""Command-line interface: python3 -m dlx --problem queens:8.

Run the solver directly and optionally write an event trace:
    python3 -m dlx --problem matrix3
    python3 -m dlx --problem queens:8 --trace out/q8.json
"""

import argparse
import json
import sys

from dlx.core import DLX, Tracer
from dlx.problems import build_problem


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--problem", default="matrix3",
                    help="matrix3 | queens:N | queens:N:ranks")
    ap.add_argument("--heuristic", choices=["S", "first"], default="S",
                    help="column choice: minimum-S (default) or leftmost")
    ap.add_argument("--trace", help="write the event trace to this JSON file")
    ap.add_argument("--quiet", action="store_true", help="only print stats")
    args = ap.parse_args(argv)

    prob = build_problem(args.problem)
    tracer = Tracer() if args.trace else None
    solver = DLX(prob["col_names"], prob["rows"],
                 primary_count=prob["primary_count"],
                 header_order=prob["header_order"],
                 heuristic=args.heuristic, tracer=tracer)
    stats = solver.solve()

    print(f"problem : {prob['name']}")
    print(f"heuristic: {args.heuristic}")
    print(f"nodes   : {stats['nodes']:,}")
    print(f"updates : {stats['updates']:,}  (per level: {stats['level_updates']})")
    print(f"solutions: {len(stats['solutions']):,}")
    if not args.quiet:
        for i, (sol, printed) in enumerate(
                zip(stats["solutions"], stats["solution_prints"])):
            labels = [prob["row_labels"][r] for r in sol]
            print(f"  #{i+1}: rows {labels}  —  printed as: {printed}")
            if i >= 19:
                print(f"  ... ({len(stats['solutions']) - 20} more)")
                break

    if args.trace:
        payload = {
            "problem": {
                "name": prob["name"],
                "col_names": prob["col_names"],
                "primary_count": prob["primary_count"],
                "header_order": prob["header_order"],
                "row_labels": prob["row_labels"],
                "rows": prob["rows"],
            },
            "heuristic": args.heuristic,
            "stats": {
                "nodes": stats["nodes"],
                "updates": stats["updates"],
                "level_updates": stats["level_updates"],
                "n_solutions": len(stats["solutions"]),
            },
            "solutions": stats["solutions"],
            "events": tracer.events,
        }
        with open(args.trace, "w") as f:
            json.dump(payload, f)
        print(f"trace   : {args.trace} ({len(tracer.events):,} events)")
