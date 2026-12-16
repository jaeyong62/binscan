"""Vercel function: GET /api/meta — rule provenance for the UI.

Same payload as GET /api/classify; kept as its own route so the page can show where the
rules come from (source, update date, rule count) before anything is classified.
"""
import json
import pathlib
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from classify import meta_response  # noqa: E402  (same directory on Vercel)


class handler(BaseHTTPRequestHandler):  # noqa: N801 - Vercel convention
    def do_GET(self) -> None:  # noqa: N802
        body = json.dumps(meta_response(), ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
