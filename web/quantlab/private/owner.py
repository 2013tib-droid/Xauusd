"""Loopback-only snapshot viewer. No file serving or external configuration."""
import argparse
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import secrets
import subprocess
import sys
import time

ADDRESS = ("127.0.0.1", 8765)
HOST = "%s:%d" % ADDRESS
URL = "http://" + HOST
ROOT = Path(__file__).resolve().parent
READY = "QUANTLAB-SYNTHETIC-V1"


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(2)
        super().setup()

    def reply(self, data, kind="text/plain"):
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; "
                         "script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data.encode())

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.send_error(403)
        if self.path == "/":
            self.reply(self.server.page, "text/html")
        elif self.path == "/status":
            self.reply(READY)
        else:
            self.send_error(404)

    def do_POST(self):
        if (self.path != "/stop" or self.headers.get("Host") != HOST
                or self.headers.get("Origin", URL) != URL
                or self.headers.get("X-QuantLab") != self.server.token):
            return self.send_error(403)
        self.server.running = False
        self.reply("STOPPED")


def serve():
    rows = json.loads((ROOT / "fixture.json").read_text(encoding="utf8"))
    template = (ROOT / "viewer.html").read_text(encoding="utf8")
    with HTTPServer(ADDRESS, Handler) as server:
        server.token = secrets.token_hex(24)
        server.page = template.replace("TOKEN", server.token).replace(
            "SNAPSHOTS", json.dumps(rows).replace("<", r"\u003c"))
        server.running = True
        while server.running:
            server.handle_request()


def request(path, token=None):
    client = HTTPConnection(*ADDRESS, timeout=3)
    try:
        client.request("POST" if token else "GET", path,
                       headers={"X-QuantLab": token} if token else {})
        response = client.getresponse()
        if response.status != 200:
            raise SystemExit("Port occupied or request rejected")
        return response.read().decode()
    finally:
        client.close()


def active():
    try:
        if request("/status") != READY:
            raise SystemExit("Unexpected service")
        return True
    except ConnectionRefusedError:
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["start", "stop", "restart", "status", "serve"])
    action = parser.parse_args().action
    if action == "serve":
        return serve()
    if action in ("stop", "restart") and active():
        token = request("/").split('data-token="', 1)[1].split('"', 1)[0]
        if request("/stop", token) != "STOPPED":
            raise SystemExit("Stop failed")
        for _ in range(30):
            if not active():
                break
            time.sleep(.1)
        else:
            raise SystemExit("Still running")
    if action in ("start", "restart") and not active():
        child = subprocess.Popen([sys.executable, "-I", __file__, "serve"],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for _ in range(50):
            time.sleep(.1)
            if child.poll() is not None:
                raise SystemExit("Startup failed. Run serve for diagnostics.")
            if active():
                break
        else:
            raise SystemExit("Startup timeout")
    running = active()
    print(READY + " " + URL if running else "STOPPED")
    if not running and action != "stop":
        sys.exit(1)


if __name__ == "__main__":
    main()
