"""Integration: preserve frozen 10-candidate, 8-fold synthetic registry."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from xauusd.research.phase03c import walk_forward_registry as mod


class TestResumeRegistry(TestCase):
    def test_registry_interrupt_and_resume_are_equivalent(self):
        source_sha = "a" * 40
        expected = mod.registry(source_sha)
        underlying = mod.run_fold
        calls = []

        def interrupt(*args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise RuntimeError("simulated interruption after fold 1")
            return underlying(*args, **kwargs)

        with TemporaryDirectory() as temp:
            with patch.object(mod, "run_fold", side_effect=interrupt):
                with self.assertRaisesRegex(RuntimeError, "after fold 1"):
                    mod.registry(source_sha, checkpoint_dir=temp)
            self.assertEqual([p.name for p in Path(temp).iterdir()], ["fold-01.json"])
            with patch.object(mod, "run_fold", wraps=underlying) as resumed:
                result = mod.registry(source_sha, checkpoint_dir=temp)
            self.assertEqual(resumed.call_count, 7)
            self.assertEqual(json.dumps(result, sort_keys=True), json.dumps(expected, sort_keys=True))
            self.assertEqual(result["training_attempt_count"], 80)
            self.assertEqual(result["historical_validation"], "BLOCKED")
            self.assertEqual(result["qualification"], "NO QUALIFIED STRATEGY")
            with patch.object(mod, "run_fold", side_effect=AssertionError("unexpected replay")):
                reread = mod.registry(source_sha, checkpoint_dir=temp)
                self.assertEqual(json.dumps(reread, sort_keys=True),
                                 json.dumps(expected, sort_keys=True))
                with self.assertRaisesRegex(ValueError, "identity"):
                    mod.registry("b" * 40, checkpoint_dir=temp)
