"""Deployable playground server for the Dancing Links paper scenarios.

Serves the static frontend and a small JSON API backed by the dlx package
(the same reusable utility as the CLI):

    GET /                                        playground frontend
    GET /static/<file>                           frontend assets
    GET /api/problems                            list of scenarios (metadata)
    GET /api/trace?problem=...&heuristic=S|first run DLX, return stats +
                                                 solutions + event trace

Run:  python3 -m webapp.server [--host 127.0.0.1] [--port 8000]
then open http://localhost:8000/

Standard library only — no third-party dependencies.
"""

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from dlx.trace import problem_metadata, run_trace

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

PLAYGROUND_PROBLEMS = [
    "matrix3", "queens:4", "queens:6", "queens:8",
    "pentomino:x23", "pentomino:x24", "pentomino:x33",
]

_CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
}

_PROBLEMS_CACHE = None
_TRACE_CACHE = {}


def problem_list():
    """Scenario metadata for /api/problems (cached; no solving involved)."""
    global _PROBLEMS_CACHE
    if _PROBLEMS_CACHE is None:
        _PROBLEMS_CACHE = [problem_metadata(spec) for spec in PLAYGROUND_PROBLEMS]
    return _PROBLEMS_CACHE


def get_trace(spec, heuristic):
    """Run (and cache) a full trace payload for the /api/trace endpoint."""
    key = (spec, heuristic)
    if key not in _TRACE_CACHE:
        _TRACE_CACHE[key] = run_trace(spec, heuristic)
    return _TRACE_CACHE[key]


class PlaygroundHandler(BaseHTTPRequestHandler):
    server_version = "DancingLinksPlayground/0.1"

    def _send_json(self, obj, status=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path, content_type):
        try:
            with open(path, "rb") as f:
                body = f.read()
        except OSError:
            self._send_json({"error": "not found"}, status=404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/problems":
            self._send_json({"problems": problem_list()})
            return

        if path == "/api/trace":
            params = parse_qs(parsed.query)
            spec = params.get("problem", [""])[0]
            heuristic = params.get("heuristic", ["S"])[0]
            if heuristic not in ("S", "first"):
                self._send_json({"error": "heuristic must be 'S' or 'first'"},
                                status=400)
                return
            if spec not in PLAYGROUND_PROBLEMS:
                self._send_json({"error": f"unknown problem: {spec!r}"},
                                status=404)
                return
            self._send_json(get_trace(spec, heuristic))
            return

        if path in ("/", "/index.html"):
            self._send_file(os.path.join(STATIC_DIR, "index.html"),
                            _CONTENT_TYPES[".html"])
            return

        if path.startswith("/static/"):
            name = path[len("/static/"):]
            full = os.path.normpath(os.path.join(STATIC_DIR, name))
            if not full.startswith(STATIC_DIR + os.path.sep):
                self._send_json({"error": "not found"}, status=404)
                return
            ext = os.path.splitext(full)[1]
            self._send_file(full, _CONTENT_TYPES.get(ext, "application/octet-stream"))
            return

        self._send_json({"error": "not found"}, status=404)


def create_server(host="127.0.0.1", port=8000):
    """Create (but do not start) the playground HTTP server."""
    return ThreadingHTTPServer((host, port), PlaygroundHandler)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args(argv)
    server = create_server(args.host, args.port)
    host, port = server.server_address[:2]
    print(f"Dancing Links playground:  http://{host}:{port}/")
    print("API: /api/problems, /api/trace?problem=...&heuristic=...")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
