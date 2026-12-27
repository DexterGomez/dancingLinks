"""Deployable playground webapp for the Dancing Links paper scenarios.

The HTTP server (webapp.server) uses the dlx package as its backend engine;
the frontend in webapp/static consumes the JSON API.
"""

from webapp.server import create_server

__all__ = ["create_server"]
