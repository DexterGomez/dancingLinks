"""Command-line interface: python3 -m dlx --problem queens:8.

Run the solver directly and optionally write a full trace payload (the same
JSON format served by the webapp API at /api/trace):

    python3 -m dlx --problem matrix3
    python3 -m dlx --problem queens:8 --trace out/q8.json
"""

import argparse
import json

from dlx.trace import run_trace


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--problem", default="matrix3",
                    help="matrix3 | queens:N | queens:N:ranks | "
                         "pentomino:x23 | x24 | x33 | full")
    ap.add_argument("--heuristic", choices=["S", "first"], default="S",
                    help="column choice: minimum-S (default) or leftmost")
    ap.add_argument("--trace", help="write the full trace payload (same format "
                    "as the webapp API) to this JSON file")
    ap.add_argument("--quiet", action="store_true", help="only print stats")
    args = ap.parse_args(argv)

    payload = run_trace(args.problem, args.heuristic,
                        collect_events=bool(args.trace))
    stats = payload["stats"]

    print(f"problem : {payload['name']}")
    print(f"heuristic: {payload['heuristic']}")
    print(f"nodes   : {stats['nodes']:,}")
    print(f"updates : {stats['updates']:,}  (per level: {stats['level_updates']})")
    print(f"solutions: {stats['n_solutions']:,}")
    if not args.quiet:
        for i, (sol, printed) in enumerate(
                zip(payload["solutions"], payload["solution_prints"])):
            labels = [payload["rowLabels"][r] for r in sol]
            print(f"  #{i+1}: rows {labels}  —  printed as: {printed}")
            if i >= 19:
                print(f"  ... ({stats['n_solutions'] - 20} more)")
                break

    if args.trace:
        with open(args.trace, "w") as f:
            json.dump(payload, f)
        print(f"trace   : {args.trace} ({len(payload['events']):,} events)")


if __name__ == "__main__":
    main()
