import os
from pathlib import Path
import shutil
import subprocess

root = Path.cwd()
scratch = Path("/tmp/quant-iqa/mutation")
scratch.mkdir(exist_ok=True)
for directory in ("xauusd", "configs", "tests"):
    shutil.copytree(root / directory, scratch / directory, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.db", "*.sqlite"))
mutations = [
    ("ignore-late-stop", "xauusd/research/phase03c/execution.py",
     "q = self.late_open", "q = None",
     "tests/test_phase_03bc_stop_remediation.py", "late_open"),
    ("bypass-content-proof", "xauusd/research/phase03c/walk_forward.py",
     "if inputs[tf] != expected:", "if False:",
     "tests/test_phase_03c_walk_forward.py", "content_news"),
    ("reallow-single-trade", "xauusd/research/phase03c/walk_forward.py",
     'minimum = load_config()["selection"]["minimum_closed_trades"]', "minimum = 1",
     "tests/test_phase_03c_walk_forward.py", "content_news"),
    ("allow-expiry-equality", "xauusd/realtime/timing_v2.py",
     ">= self.expires_at:", "> self.expires_at:",
     "tests/realtime/test_phase_05a_timing_v2.py", "expiry"),
]
for name, target, old, new, suite, selection in mutations:
    path = scratch / target
    original = path.read_text()
    assert original.count(old) == 1
    try:
        path.write_text(original.replace(old, new))
        result = subprocess.run(
            ["python", "-B", "-m", "pytest", "-q", suite, "-k", selection],
            cwd=scratch, env=dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1"),
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        print(name, "KILLED" if result.returncode == 1 else f"EXIT_{result.returncode}", flush=True)
        print("\n".join(result.stdout.strip().splitlines()[-6:]), flush=True)
    finally:
        path.write_text(original)
