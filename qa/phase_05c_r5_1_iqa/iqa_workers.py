"""Spawn-picklable fake SDK factories for the IQA worker lifecycle probes.

Nothing here imports MetaTrader5 or opens a network connection.
"""

from dataclasses import dataclass
import os
import subprocess
import sys
import time


@dataclass(frozen=True)
class Spec:
    symbol: str = "XAUUSD"
    tick_size: float = 0.01


class BlockingSDK:
    """connect() succeeds; pages() blocks inside the child like a hung SDK call.

    With ``descendant`` set, connect() also starts a long-lived grandchild and
    records its PID, standing in for a terminal or helper the SDK may launch.
    """

    def __init__(self, symbol, environment, descendant=None):
        self.descendant = descendant
        self.account = (7001, "iqa-audit")
        self.instrument = None

    def connect(self):
        self.instrument = Spec()
        if self.descendant:
            child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"],
                                     start_new_session=False)
            with open(self.descendant, "w") as handle:
                handle.write(str(child.pid))

    def pages(self, low, high, *, max_calls, timer_ns):
        time.sleep(3600)

    def native_bid_m1(self, start_ms):
        time.sleep(3600)

    def close(self):
        pass


def pid_alive(pid):
    if sys.platform == "win32":
        raise NotImplementedError
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:  # a zombie still answers kill(0); treat it as gone
        with open(f"/proc/{pid}/stat") as handle:
            return handle.read().split(")")[-1].split()[0] != "Z"
    except FileNotFoundError:
        return False
