#!/usr/bin/env python3
"""API tests for the playground webapp server (webapp/server.py).

Runs the server on an ephemeral port and exercises the JSON API and static
file serving over HTTP.

Run from the repository root:  python3 tests/test_server.py
"""

import json
import os
import sys
import threading
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from webapp.server import create_server

FAILURES = []


def check(label, actual, expected):
    ok = actual == expected
    status = "PASS" if ok else "FAIL"
    print(f"  [{status}] {label}: {actual!r}" + ("" if ok else f"  (expected {expected!r})"))
    if not ok:
        FAILURES.append(label)


def get(url):
    try:
        with urllib.request.urlopen(url) as res:
            return res.status, res.headers.get("Content-Type", ""), res.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.read()


def main():
    server = create_server("127.0.0.1", 0)  # port 0 -> ephemeral port
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        print("== Playground API ==")
        status, _, body = get(base + "/api/problems")
        check("GET /api/problems status", status, 200)
        problems = json.loads(body)["problems"]
        check("scenario specs", [p["spec"] for p in problems],
              ["matrix3", "queens:4", "queens:6", "queens:8",
               "pentomino:x23", "pentomino:x24", "pentomino:x33"])
        check("all scenarios have names and groups",
              all(p["name"] and p["group"] for p in problems), True)
        check("pentomino scenarios have board metadata",
              all(p["hasBoard"] for p in problems if p["spec"].startswith("pentomino")), True)
        check("queens scenarios have board metadata",
              all(p["hasBoard"] for p in problems if p["spec"].startswith("queens")), True)

        status, _, body = get(base + "/api/trace?problem=matrix3")
        check("GET /api/trace?problem=matrix3 status", status, 200)
        payload = json.loads(body)
        check("matrix3 stats.updates (S heuristic)", payload["stats"]["updates"], 30)
        check("matrix3 solutions", len(payload["solutions"]), 1)
        check("matrix3 events encoded as arrays",
              all(isinstance(e, list) for e in payload["events"]), True)
        check("matrix3 spec echoed", payload["spec"], "matrix3")

        _, _, body = get(base + "/api/trace?problem=matrix3&heuristic=first")
        check("matrix3 stats.updates (leftmost heuristic)",
              json.loads(body)["stats"]["updates"], 35)

        _, _, body = get(base + "/api/trace?problem=queens:4")
        payload = json.loads(body)
        check("queens:4 nodes", payload["stats"]["nodes"], 13)
        check("queens:4 solutions", len(payload["solutions"]), 2)
        check("queens:4 board metadata kind", payload["board"]["kind"], "queens")

        status, _, body = get(base + "/api/trace?problem=bogus")
        check("unknown problem status", status, 404)
        check("unknown problem returns JSON error", "error" in json.loads(body), True)

        status, _, _ = get(base + "/api/trace?problem=matrix3&heuristic=bogus")
        check("invalid heuristic status", status, 400)

        status, ctype, body = get(base + "/")
        check("GET / status", status, 200)
        check("GET / content type is HTML", ctype.startswith("text/html"), True)
        check("GET / serves the playground", b"Dancing Links" in body, True)

        status, ctype, _ = get(base + "/static/player.js")
        check("GET /static/player.js status", status, 200)
        check("player.js content type", "javascript" in ctype, True)

        status, _, _ = get(base + "/static/../server.py")
        check("path traversal blocked", status, 404)

        status, _, _ = get(base + "/no-such-route")
        check("unknown route status", status, 404)
    finally:
        server.shutdown()
        server.server_close()

    print()
    if FAILURES:
        print(f"{len(FAILURES)} FAILURES:")
        for f in FAILURES:
            print(f"  - {f}")
        sys.exit(1)
    print("All server checks passed.")


if __name__ == "__main__":
    main()
