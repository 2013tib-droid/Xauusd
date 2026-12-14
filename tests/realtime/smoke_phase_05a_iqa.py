"""Smoke-test generated journals through the CLI and the loopback API."""

from contextlib import contextmanager
import json
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def request(port, route, method="GET"):
    address = f"http://127.0.0.1:{port}{route}"
    try:
        with urlopen(Request(address, method=method), timeout=3) as response:
            return response.status, json.load(response)
    except HTTPError as response:
        return response.code, json.load(response)


@contextmanager
def server(database):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    command = [sys.executable, "-m", "xauusd.realtime", "serve", "--db", database, "--port", str(port)]
    with subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as running:
        try:
            expiry = monotonic() + 5
            while monotonic() < expiry:
                try:
                    if request(port, "/openapi.json")[0] == 200:
                        break
                except URLError:
                    sleep(.05)
            else:
                raise RuntimeError("local HTTP server unavailable")
            yield port
        finally:
            running.terminate()
            running.wait(timeout=5)


def main():
    routes = ("/health", "/api/v1/market", "/api/v1/candles?limit=2",
              "/api/v1/signals/history", "/api/v1/signals/latest", "/api/v1/system/status",
              "/openapi.json")
    with TemporaryDirectory(prefix="iqa-demo-") as directory:
        for source in ("recorded", "mock"):
            database = str(Path(directory) / f"{source}.db")
            command = [sys.executable, "-m", "xauusd.realtime", "replay", "--source", source, "--db", database]
            first = subprocess.check_output(command, text=True)
            if source == "recorded":
                assert subprocess.check_output(command, text=True) == first
            print(f"{source} {first.strip()}")
            with server(database) as port:
                for route in routes:
                    status, body = request(port, route)
                    assert status == (503 if route == "/health" else 200), (route, status, body)
                    if "/latest" in route:
                        assert all(not row["actionable_now"] for row in body["items"])
                    print(status, route)
                assert request(port, "/api/v1/candles?timeframe=M3")[0] == 422
                assert request(port, "/api/v1/signals/latest?strategy_id=S01&strategy_id=S02")[0] == 422
                assert request(port, "/api/v1/market", "POST")[0] == 405
                print("422 invalid timeframe and duplicate strategy_id, 405 POST /api/v1/market")


if __name__ == "__main__":
    main()
