"""Exercise the launcher with the actual HDR2 workflows and an in-memory broker."""

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import mt5_history_export as exporter

SPEC = importlib.util.spec_from_file_location("controller", Path(__file__).with_name("controller.py"))
ops = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ops)
invoke_exporter = ops.invoke


class FakeBroker:
    __version__ = "5.0.6231"
    COPY_TICKS_ALL = 0
    TIMEFRAME_M1 = 1

    def __init__(self, connected=True, empty=False):
        self.connected = connected
        self.empty = empty
        self.requests = []

    def initialize(self, terminal, *, timeout):
        return True

    def terminal_info(self):
        return SimpleNamespace(connected=self.connected, build=100, maxbars=1000)

    def account_info(self):
        return SimpleNamespace(company="XM PRIVATE_COMPANY", server="XM-PrivateServer",
                               trade_mode=0, login=123456789)

    def symbol_info(self, name):
        return SimpleNamespace(custom=False, visible=True, name="GOLD.private", currency_base="XAU",
                               currency_profit="USD", chart_mode=0, digits=2, point=0.01,
                               trade_contract_size=100)

    def version(self):
        return (500, 100, "mock")

    def shutdown(self):
        pass

    def copy_ticks_range(self, symbol, start, end, kind):
        self.requests.append((symbol, start, end))
        return self.rows("tick", start)

    def copy_rates_range(self, symbol, kind, start, end):
        self.requests.append((symbol, start, end))
        return self.rows("m1", start)

    def rows(self, kind, start):
        fields = tuple(sorted(exporter.FIELDS[kind]))
        values = dict.fromkeys(fields, 1)
        values.update(time=int(start.timestamp()), time_msc=int(start.timestamp()) * 1000,
                      bid=2317.25, ask=2317.50, open=2317.25, high=2317.25,
                      low=2317.25, close=2317.25, last=0)
        return Rows([] if self.empty else [Row((key, values[key]) for key in fields)], fields)


class Row(dict):
    def __iter__(self):
        return iter(self.values())


class Rows(list):
    def __init__(self, rows, fields):
        super().__init__(rows)
        self.dtype = SimpleNamespace(names=fields)


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.terminal = self.root / "terminal64.exe"
        self.terminal.touch()
        self.config = {"terminal": str(self.terminal), "server": "XM-PrivateServer", "symbol": "GOLD.private"}
        self.broker = FakeBroker()

    def invoke_fake(self, _stage, args):
        def worker(request, _timeout):
            with (patch.object(sys, "platform", "win32"),
                  patch.object(exporter.importlib, "import_module", return_value=self.broker)):
                return exporter.worker(request)

        acquire = exporter.acquire
        stdout = io.StringIO()
        with (patch.object(exporter, "call_worker", worker),
              patch.object(exporter, "acquire", side_effect=lambda *args: acquire(*args, runner=worker)),
              patch.object(exporter.time, "sleep"),
              contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(io.StringIO())):
            try:
                returncode = exporter.main(args)
            except SystemExit as error:
                returncode = error.code
        result = SimpleNamespace(returncode=returncode, stdout=stdout.getvalue())
        with patch.object(ops.subprocess, "run", return_value=result):
            return invoke_exporter(self.root, args)

    def operation(self, operation):
        with patch.object(ops, "invoke", side_effect=self.invoke_fake):
            return ops.run(operation, self.root, "5.1.19041.1", self.config, "a" * 40,
                           self.root, exporter)

    def test_missing_dependencies(self):
        with (patch.object(sys, "platform", "win32"), patch.object(sys, "prefix", "venv"),
              patch.object(ops.platform, "machine", return_value="AMD64"),
              patch.object(ops.metadata, "version", side_effect=ops.metadata.PackageNotFoundError)):
            self.assertEqual(struct.calcsize("P"), 8)
            with self.assertRaisesRegex(ops.Blocked, "DEPENDENCY_UNAVAILABLE"):
                ops.runtime(True)

    def test_invalid_configuration(self):
        self.config["symbol"] = "--start 2020-01-01"
        with self.assertRaisesRegex(ops.Blocked, "INVALID_CONFIGURATION"):
            self.operation("pilot")
        self.assertFalse(self.broker.requests)

    def test_disconnected(self):
        self.broker.connected = False
        with self.assertRaisesRegex(ops.Blocked, "DISCONNECTED"):
            self.operation("pilot")
        self.assertFalse(self.broker.requests)

    def test_empty_responses(self):
        self.broker.empty = True
        result = self.operation("pilot")
        self.assertEqual(result["status"], "ACQUISITION_NOT_VERIFIED")
        self.assertEqual({item["status"] for item in result["capture"]["receipts"]}, {"EMPTY_UNCLASSIFIED"})

    def test_interrupted_acquisition_resumes_through_exporter(self):
        with patch.object(self.broker, "copy_ticks_range", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.operation("pilot")
        status = self.operation("status")["acquisition"]["pilot"]
        self.assertEqual(status["status"], "INTERRUPTED_OR_IN_PROGRESS")
        self.assertEqual({item["status"] for item in status["receipts"]}, {"OBSERVED", "UNATTEMPTED"})
        self.assertEqual(self.operation("pilot")["status"], "OBSERVED")
        self.assertEqual(len(self.broker.requests), 2)

    def test_failed_validation(self):
        self.operation("pilot")
        original = self.broker.rows
        def crossed(kind, start):
            rows = original(kind, start)
            if kind == "tick":
                rows[0]["ask"] = 2316
            return rows
        self.assertEqual(self.operation("validate")["status"], "DIAGNOSTIC_ONLY")
        # Start a separate capture with crossed quotes through the same exporter.
        (self.root / "pilot").rename(self.root / "first-pilot")
        with patch.object(self.broker, "rows", side_effect=crossed):
            self.operation("pilot")
        self.assertEqual(self.operation("validate")["status"], "FAILED")
        self.assertEqual(self.operation("status")["diagnostics"]["status"], "FAILED")

    def test_redaction_and_fixed_windows(self):
        self.operation("pilot")
        self.operation("probes")
        self.operation("validate")
        self.operation("evidence")
        text = (self.root / "evidence-review.json").read_text()
        for item in ("PRIVATE_COMPANY", "XM-PrivateServer", "123456789", "GOLD.private",
                     "2317.25", "terminal64.exe", str(self.root)):
            self.assertNotIn(item, text)
        report = json.loads(text)
        self.assertEqual(report["candidate_sha"], "a" * 40)
        self.assertEqual(report["actual_xm_connectivity"], "NOT VERIFIED")
        self.assertEqual(report["provider_qualification"], "NO QUALIFIED PROVIDER")
        self.assertEqual(report["phase_04"], "UNAUTHORIZED")
        self.assertEqual(report["diagnostics"]["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(set(report["acquisition"]["probes"]["monthly"]),
                         {"2020-01", "2020-03", "2023-03", "2025-03", "2026-11"})
        self.assertEqual(len(self.broker.requests), 32)
        for _, start, end in self.broker.requests:
            self.assertEqual((end - start).total_seconds(), 3600)
        self.assertEqual(self.broker.requests[0][1].isoformat(), "2026-11-30T14:00:00+00:00")

    def test_tampered_raw_invalidates_status(self):
        self.operation("pilot")
        raw = next((self.root / "pilot" / "raw").glob("*.csv"))
        raw.write_text("changed")
        with self.assertRaisesRegex(ValueError, "fingerprint mismatch"):
            self.operation("status")

    def test_dependency_mismatch(self):
        source = self.root / "scripts"
        source.mkdir()
        (source / "mt5_history_export.py").write_text("tampered")
        with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="a".encode() * 40)):
            # The dirty status check is independent of the byte check.
            with self.assertRaisesRegex(ops.Blocked, "LAUNCHER_MODIFIED"):
                ops.verified_sources(self.root)
        responses = [b"", b"a" * 40, b""]
        with patch.object(subprocess, "run", side_effect=[SimpleNamespace(stdout=data) for data in responses]):
            with self.assertRaisesRegex(ops.Blocked, "DEPENDENCY_MISMATCH"):
                ops.verified_sources(self.root)

    def test_no_full_period_operation_or_success_from_exit(self):
        for operation in ("full", "acquire", "probe", "--start"):
            with self.assertRaisesRegex(ops.Blocked, "OPERATION_NOT_AVAILABLE"):
                ops.command(operation, self.root)
        with patch.object(ops, "invoke", return_value=True):
            result = ops.run("pilot", self.root, "7.4.0", self.config, "a" * 40, self.root, exporter)
        self.assertEqual(result["status"], "ACQUISITION_NOT_VERIFIED")


if __name__ == "__main__":
    unittest.main()
