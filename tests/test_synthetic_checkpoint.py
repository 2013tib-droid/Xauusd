"""Tests for local synthetic-only fold checkpoints."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from xauusd.research.phase03c.synthetic_checkpoint import checkpoint


def validate(record):
    if not isinstance(record, dict) or record.get("source") != "synthetic":
        raise ValueError("not synthetic")


def interrupted():
    raise RuntimeError("interrupted")


class TestCheckpoint(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)

    def test_resume_and_interrupted_next_fold(self):
        first, second = self.path / "fold-01.json", self.path / "fold-02.json"
        record = {"source": "synthetic", "marker": 1}
        self.assertEqual(checkpoint(first, {"fold": 1}, lambda: record, validate), record)
        with self.assertRaises(RuntimeError):
            checkpoint(second, {"fold": 2}, interrupted, validate)
        self.assertFalse(second.exists())
        self.assertEqual(checkpoint(first, {"fold": 1}, interrupted, validate), record)
        self.assertEqual(checkpoint(second, {"fold": 2}, lambda: record, validate), record)

    def test_identity_and_digest_are_fail_closed(self):
        path = self.path / "fold.json"
        record = {"source": "synthetic"}
        self.assertEqual(checkpoint(path, {"commit": "old"}, lambda: record, validate), record)
        with self.assertRaisesRegex(ValueError, "identity"):
            checkpoint(path, {"commit": "new"}, interrupted, validate)
        data = json.loads(path.read_text())
        data["record"]["marker"] = "changed"
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "digest"):
            checkpoint(path, {"commit": "old"}, interrupted, validate)

    def test_incomplete_and_non_synthetic_not_repaired(self):
        path = self.path / "fold.json"
        with self.assertRaisesRegex(ValueError, "not synthetic"):
            checkpoint(path, {}, lambda: {"source": "historical"}, validate)
        self.assertFalse(path.exists())
        path.write_text("{")
        with self.assertRaises(ValueError):
            checkpoint(path, {}, interrupted, validate)

    def test_atomic_write_failure_leaves_no_partial_checkpoint(self):
        path = self.path / "fold.json"
        with patch("xauusd.research.phase03c.synthetic_checkpoint.os.replace",
                   side_effect=OSError("replacement failed")):
            with self.assertRaises(OSError):
                checkpoint(path, {}, lambda: {"source": "synthetic"}, validate)
        self.assertEqual(list(self.path.iterdir()), [])

    def test_duplicate_key_refused(self):
        path = self.path / "fold.json"
        path.write_text('{"record":{},"record":{}}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            checkpoint(path, {}, interrupted, validate)
