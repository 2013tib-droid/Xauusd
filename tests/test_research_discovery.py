import json
from unittest import TestCase
from unittest.mock import patch

from xauusd.research import config, discovery


class TestDiscoveryInventory(TestCase):
    def test_covers_the_registered_family_without_expansion(self):
        result = discovery.inventory()
        actual = [candidate for row in result["families"] for candidate in row["candidate_ids"]]
        expected = [f"{sid}-M{tf}" for sid in config.EXPERIMENTS for tf in config.TIMEFRAMES]
        self.assertEqual(actual, expected)
        self.assertEqual(result["registered_candidate_count"], 10)
        self.assertEqual(result["strategy_config_hash"], config.load_config().hash)

    def test_liquidity_sweep_is_explicitly_not_registered(self):
        result = discovery.inventory()
        sweep, = (row for row in result["families"] if row["family"] == "liquidity_sweep")
        self.assertIsNone(sweep["strategy_id"])
        self.assertEqual(sweep["candidate_ids"], [])
        self.assertEqual(sweep["research_status"], "DEFERRED_NOT_REGISTERED")

    def test_metadata_only_and_deterministic(self):
        result = discovery.inventory()
        self.assertEqual(result["purpose"], "DISCOVERY_PLANNING_METADATA_ONLY")
        self.assertEqual(result["qualification"], "NO QUALIFIED STRATEGY")
        self.assertEqual(result["historical_execution"], "BLOCKED")
        self.assertEqual(json.dumps(result, sort_keys=True, allow_nan=False),
                         json.dumps(discovery.inventory(), sort_keys=True, allow_nan=False))
        result["families"][0]["candidate_ids"].clear()
        self.assertEqual(discovery.inventory()["registered_candidate_count"], 10)

    def test_refuses_family_or_timeframe_drift(self):
        for field, value in (("EXPERIMENTS", config.EXPERIMENTS + ("S06",)),
                             ("TIMEFRAMES", (5, 15, 30))):
            with self.subTest(field=field), patch.object(discovery, field, value):
                with self.assertRaisesRegex(ValueError, "taxonomy"):
                    discovery.inventory()

    def test_refuses_route_or_strategy_registry_drift(self):
        for field in ("ROUTES", "STRATEGIES"):
            with self.subTest(field=field), patch.object(discovery, field, {}):
                with self.assertRaisesRegex(ValueError, "registry"):
                    discovery.inventory()
