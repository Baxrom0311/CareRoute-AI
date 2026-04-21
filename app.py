from __future__ import annotations

import json
import mimetypes
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from triage_engine import TriageEngine


ROOT_DIR = Path(__file__).parent
STATIC_DIR = ROOT_DIR / "static"
ENGINE = TriageEngine()
SESSIONS = {}


class AppHandler(BaseHTTPRequestHandler):
    server_version = "CareRouteAI/0.1"

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/":
            return self.serve_file(STATIC_DIR / "index.html")
        if parsed.path.startswith("/static/"):
            relative_path = parsed.path.removeprefix("/static/")
            return self.serve_file(STATIC_DIR / relative_path)

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        payload = self.read_json()
        if payload is None:
            return

        if parsed.path == "/api/session":
            location = payload.get("location") or {}
            state, response = ENGINE.create_session(location)
            SESSIONS[state["session_id"]] = state
            return self.send_json(response)

        if parsed.path == "/api/chat":
            session_id = payload.get("session_id")
            message = payload.get("message", "")
            location = payload.get("location") or {}

            if not session_id or session_id not in SESSIONS:
                state, _ = ENGINE.create_session(location)
                SESSIONS[state["session_id"]] = state
                session_id = state["session_id"]

            state = SESSIONS[session_id]
            response = ENGINE.process_message(state, message, location)
            return self.send_json(response)

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def serve_file(self, file_path: Path):
        if not file_path.exists() or not file_path.is_file():
            return self.send_error(HTTPStatus.NOT_FOUND, "File not found")

        mime_type, _ = mimetypes.guess_type(file_path.name)
        mime_type = mime_type or "application/octet-stream"
        body = file_path.read_bytes()

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{mime_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length_header = self.headers.get("Content-Length", "0")
        try:
            length = int(length_header)
        except ValueError:
            length = 0

        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            self.send_error(HTTPStatus.BAD_REQUEST, "Invalid JSON body")
            return None

    def send_json(self, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


def run():
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), AppHandler)
    print(f"CareRoute AI running on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
