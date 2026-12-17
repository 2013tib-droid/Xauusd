import hashlib
import unittest

from xauusd.smallcap import BASE_RATES, POLICIES, MIN_CLOSED_TRADES
from xauusd.smallcap.kelayakan import CAPITAL_LADDER
from xauusd.smallcap.ladder_smoke import SMOKE_PATHS, canonical_json, main, report
from xauusd.smallcap.spec import stress_set


class TestLadderSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = report()

    def test_every_prespecified_case_and_arm_is_present(self):
        r = self.result
        self.assertFalse(r["qualified"])
        self.assertEqual(r["historical_execution"], "BLOCKED")
        self.assertIsNone(r["capital_selection"])
        self.assertEqual([(c["profile"], c["capital_usd"]) for c in r["cases"]],
                         [("micro", CAPITAL_LADDER[0])] +
                         [("standard", c) for c in CAPITAL_LADDER])
        bootstrap_count = 0
        refused_count = 0
        for c in r["cases"]:
            e = c["result"]
            self.assertEqual(e["synthetic"], r["fixture"])
            self.assertFalse(e["spec"]["qualified"])
            self.assertEqual(e["initial_equity"], c["capital_usd"])
            self.assertEqual([(a["base_rate"], a["policy"]) for a in e["arms"]],
                             [(rate, policy) for rate in BASE_RATES for policy in POLICIES])
            for a in e["arms"]:
                if a["chronological"]["closed_trades"] < MIN_CLOSED_TRADES:
                    self.assertNotIn("bootstrap", a)
                    refused_count += 1
                else:
                    self.assertEqual(set(a["bootstrap"]), {s.name for s in stress_set()})
                    bootstrap_count += 1
                    for b in a["bootstrap"].values():
                        self.assertEqual(b["paths"], SMOKE_PATHS)
                        self.assertLessEqual(b["paths_under_floor"], SMOKE_PATHS)
                        self.assertLessEqual(b["censored_paths"], SMOKE_PATHS)
                        for key in ("p_hit_50pct_loss", "p_ruin", "p_end_above_initial"):
                            p = b[key]
                            self.assertLessEqual(p["bound_low"], p["p"])
                            self.assertLessEqual(p["p"], p["bound_high"])
        self.assertGreater(bootstrap_count, 0)
        self.assertGreater(refused_count, 0)

    def test_reproducibility_and_digest(self):
        r = self.result
        self.assertEqual(canonical_json(r), canonical_json(report()))
        payload = {k: v for k, v in r.items() if k != "sha256"}
        self.assertEqual(r["sha256"], hashlib.sha256(canonical_json(payload).encode()).hexdigest())

    def test_cli_rejects_external_input(self):
        with self.assertRaises(SystemExit) as raised:
            main(["--units", "must-not-read.csv"])
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
