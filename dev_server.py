"""Local dev server: static files + /api/classify + /api/meta in one process.

  python3 dev_server.py            # http://localhost:8787
  PORT=9000 python3 dev_server.py
"""
from __future__ import annotations

import json
import os
import pathlib
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "api"))
import classify as classify_mod  # noqa: E402

API_ROUTES = ("/api/classify", "/api/meta")


class DevHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _json(self, code: int, obj: dict) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.split("?")[0] in API_ROUTES:
            self._json(200, classify_mod.meta_response())
            return
        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        if self.path.split("?")[0] != "/api/classify":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
            has_items = isinstance(payload.get("items"), list) and bool(payload.get("items"))
            if not payload.get("image_base64") and not str(payload.get("item_name") or "").strip() and not has_items:
                self._json(400, {"error": "image_base64 또는 item_name이 필요합니다"})
                return
            self._json(200, classify_mod.classify(payload))
        except Exception as exc:  # noqa: BLE001
            self._json(500, {"error": str(exc)})

    def log_message(self, fmt: str, *args) -> None:  # quiet
        sys.stderr.write("[dev] " + fmt % args + "\n")


def serve(port: int = 8787) -> None:
    key = "있음" if os.getenv("GEMINI_API_KEY", "").strip() else "없음 → 데모/직접입력 모드"
    print(f"http://localhost:{port}  (Gemini 키 {key})")
    ThreadingHTTPServer(("0.0.0.0", port), DevHandler).serve_forever()


if __name__ == "__main__":
    serve(int(os.getenv("PORT", "8787")))
