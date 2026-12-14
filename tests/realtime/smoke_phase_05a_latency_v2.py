"""Check the public CLI and loopback HTTP using generated v2 fixtures."""

from contextlib import contextmanager
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import URLError

from smoke_phase_05a_iqa import request


@contextmanager
def server(database):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    command = [sys.executable, "-m", "xauusd.realtime", "serve", "--execution-contract", "v2",
               "--db", database, "--port", str(port)]
    with subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
        try:
            deadline = monotonic() + 10
            while monotonic() < deadline:
                try:
                    if request(port, "/openapi.json")[0] == 200:
                        break
                except URLError:
                    sleep(.05)
            else:
                raise RuntimeError("v2 HTTP server unavailable")
            yield port
        finally:
            process.terminate()
            process.wait(timeout=5)


def main():
    routes = ("/api/v2/market", "/api/v2/candles?limit=2", "/api/v2/signals/history",
              "/api/v2/signals/latest", "/api/v2/system/status", "/health")
    with TemporaryDirectory(prefix="latency-v2-") as directory:
        for source in ("recorded", "mock"):
            database = str(Path(directory) / f"{source}.db")
            command = [sys.executable, "-m", "xauusd.realtime", "replay", "--execution-contract", "v2",
                       "--source", source, "--db", database]
            first = subprocess.check_output(command, text=True)
            if source == "recorded":
                assert subprocess.check_output(command, text=True) == first
            print(f"{source} {first.strip()}")
            with server(database) as port:
                for route in routes:
                    status, body = request(port, route)
                    assert status == (503 if route == "/health" else 200), (route, status, body)
                    assert body["execution_contract_version"] == "2.0.0"
                    if route.endswith("/latest"):
                        if source == "mock":
                            assert body["items"]
                        assert all(item["validated_executable_reference"] is None
                                   and item["historical_qualification"] == "NOT_QUALIFIED"
                                   for item in body["items"])
                    print(status, route)
                assert request(port, "/api/v2/signals/latest?timeframe=M3")[0] == 422
                assert request(port, "/api/v2/signals/latest?limit=1&limit=2")[0] == 422
                assert request(port, "/api/v2/market", "POST")[0] == 405
                assert request(port, "/api/v1/signals/latest")[0] == 404


if __name__ == "__main__":
    main()
