#!/usr/bin/env python3
"""Local web dashboard for LinkCompare. No package installation required."""
from __future__ import annotations

import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading
import webbrowser
from urllib.parse import urlsplit

import linkcompare

ROOT = Path(__file__).resolve().parent
ASSETS = {"/": ("desktop.html", "text/html; charset=utf-8"),
          "/desktop.css": ("desktop.css", "text/css; charset=utf-8"),
          "/desktop.js": ("desktop.js", "text/javascript; charset=utf-8"),
          "/speedcheck.mjs": ("speedcheck.mjs", "text/javascript; charset=utf-8")}
MAX_BODY = 8192


def parse_probe(data):
    if not isinstance(data, dict):
        raise ValueError("Expected an object")
    label = data.get("label")
    if not isinstance(label, str) or not label.strip() or len(label) > 80:
        raise ValueError("Enter a label of 1–80 characters")
    raw = data.get("targets")
    if not isinstance(raw, list) or not 1 <= len(raw) <= 3:
        raise ValueError("Enter between one and three targets")
    if any(not isinstance(x, str) or len(x) > 500 for x in raw):
        raise ValueError("Invalid target")
    targets = list(dict.fromkeys(linkcompare.normalize_target(x) for x in raw))
    samples = data.get("samples", 5)
    if type(samples) is not int or not 1 <= samples <= 10:
        raise ValueError("Samples must be an integer from 1 to 10")
    return label.strip(), targets, samples


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port=8765):
        super().__init__(("127.0.0.1", port), Handler)
        self.token = secrets.token_urlsafe(24)
        self.busy = threading.Lock()

    @property
    def origin(self):
        return f"http://127.0.0.1:{self.server_port}"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass  # do not log target names or local metadata

    def allowed(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def respond(self, code, body, mime):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; connect-src 'self' https://speed.cloudflare.com; "
                         "style-src 'self'; script-src 'self'; object-src 'none'; "
                         "base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def json_response(self, code, value):
        self.respond(code, json.dumps(value, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        if not self.allowed():
            return self.json_response(403, {"error": "Only the local dashboard may access this server."})
        path = urlsplit(self.path).path
        if path not in ASSETS:
            return self.json_response(404, {"error": "Not found"})
        name, mime = ASSETS[path]
        body = (ROOT / name).read_bytes()
        if path == "/":
            body = body.replace(b"{{LOCAL_TOKEN}}", self.server.token.encode("ascii"))
        self.respond(200, body, mime)

    def do_HEAD(self):
        if not self.allowed() or urlsplit(self.path).path != "/health":
            self.send_response(404)
        else:
            self.send_response(204)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def do_POST(self):
        if not self.allowed() or self.headers.get("Origin") != self.server.origin or not hmac.compare_digest(
            self.headers.get("X-LinkCompare-Token", ""), self.server.token
        ):
            return self.json_response(403, {"error": "Invalid local origin or session token"})
        if self.path != "/api/probe":
            return self.json_response(404, {"error": "Not found"})
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self.json_response(415, {"error": "Expected JSON"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= MAX_BODY:
                raise ValueError("Invalid request size")
            label, targets, samples = parse_probe(json.loads(self.rfile.read(length)))
        except (ValueError, UnicodeError) as error:
            return self.json_response(400, {"error": str(error)})
        if not self.server.busy.acquire(blocking=False):
            return self.json_response(409, {"error": "A test is already running"})
        try:
            report = linkcompare.make_report(label, targets, samples, 3.0, .5)
            self.json_response(200, report)
        except (OSError, ValueError):
            self.json_response(500, {"error": "Local test could not complete"})
        finally:
            self.server.busy.release()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    with LocalServer(args.port) as server:
        print(f"LinkCompare Desktop: {server.origin}/ (Ctrl+C to stop)")
        if not args.no_browser:
            threading.Timer(.3, webbrowser.open, args=(server.origin + "/",)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
