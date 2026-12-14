"""Build a disposable synthetic v2 journal, then serve the local dashboard."""

from argparse import ArgumentParser, ArgumentTypeError
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
import webbrowser

import uvicorn

from web.quantlab.serve import create_dashboard_app

PRIVATE_LAN = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


def local_address(value):
    try:
        address = IPv4Address(value)
    except ValueError as error:
        raise ArgumentTypeError("Use 127.0.0.1 or your computer's private LAN IPv4 address.") from error
    if value != "127.0.0.1" and not any(address in network for network in PRIVATE_LAN):
        raise ArgumentTypeError("Use 127.0.0.1 or your computer's private LAN IPv4 address.")
    return str(address)


def open_when_ready(server, url, stopped):
    while not stopped.wait(0.1):
        if server.started:
            webbrowser.open(url)
            return


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=local_address, default="127.0.0.1")
    parser.add_argument("--port", type=int, choices=range(1, 65536), metavar="PORT", default=3000)
    parser.add_argument("--no-browser", action="store_true", help="Print the URL and keep the browser closed")
    args = parser.parse_args()
    if not (Path(__file__).resolve().parent / "dist" / "index.html").is_file():
        parser.error("Build the dashboard with npm --prefix web/quantlab run build")

    with TemporaryDirectory(prefix="quantlab-demo-") as directory:
        database = Path(directory) / "synthetic-v2.sqlite"
        run([sys.executable, "-m", "xauusd.realtime", "replay", "--source", "mock",
             "--execution-contract", "v2", "--db", str(database)], check=True)
        app = create_dashboard_app(database)
        server = uvicorn.Server(uvicorn.Config(app, host=args.host, port=args.port))
        url = f"http://{args.host}:{args.port}/"
        print(f"Synthetic dashboard at {url}  (Ctrl+C to stop)", flush=True)
        stopped = Event()
        if not args.no_browser:
            Thread(target=open_when_ready, args=(server, url, stopped), daemon=True).start()
        try:
            server.run()
        finally:
            stopped.set()


if __name__ == "__main__":
    main()
