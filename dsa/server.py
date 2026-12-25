from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .service import log_payload
from .store import Repo

MAX_BODY_BYTES = 2_000_000


def make_handler(repo: Repo, config: dict, do_git: bool = True):
    class Handler(BaseHTTPRequestHandler):
        server_version = "dsa-serve/0.1"

        def _cors_headers(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")

        def _send_json(self, status: int, body: dict) -> None:
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self._cors_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(204)
            self._cors_headers()
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            if self.path.rstrip("/") == "/health":
                self._send_json(200, {"ok": True, "service": "dsa-serve"})
            else:
                self._send_json(404, {"ok": False, "error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path.rstrip("/") != "/log":
                self._send_json(404, {"ok": False, "error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                length = 0
            if length <= 0:
                self._send_json(400, {"ok": False, "error": "empty body"})
                return
            if length > MAX_BODY_BYTES:
                self._send_json(413, {"ok": False, "error": "payload too large"})
                return
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._send_json(400, {"ok": False, "error": f"invalid JSON: {exc}"})
                return
            try:
                result = log_payload(repo, config, payload, do_git=do_git)
            except ValueError as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
                return
            except Exception as exc:  # pragma: no cover - defensive
                self._send_json(500, {"ok": False, "error": f"{type(exc).__name__}: {exc}"})
                return
            self._send_json(200, result)

        def log_message(self, fmt: str, *args) -> None:  # noqa: A003
            sys.stderr.write(f"[dsa-serve] {self.address_string()} - {fmt % args}\n")

    return Handler


def serve(repo: Repo, config: dict, port: int | None = None, do_git: bool = True) -> None:
    if port is None:
        port = int(config.get("serve", {}).get("port") or 8765)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(repo, config, do_git=do_git))
    print(f"dsa-serve listening on http://127.0.0.1:{port} (POST /log, GET /health)")
    print(f"repo: {repo.root}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping dsa-serve.")
    finally:
        server.server_close()
