"""Offline-only guard tests; network is not used."""
import unittest
from copy import deepcopy
from decimal import Decimal
from tools.run_quote_only_development_pilot import (
    money, verify_key, prepare_request, MODEL, CAP,
)
from evaluation.quote_only_judge import quote_only_schema


class ExecutionGuards(unittest.TestCase):
    def test_new_capped_key(self):
        verify_key({"limit": 0.25, "limit_remaining": 0.25,
                    "limit_reset": None, "usage": 0})

    def test_reject_uncapped_key(self):
        for limit in (None, 0.26, 0, 18):
            with self.assertRaises(ValueError):
                verify_key({"limit": limit, "limit_remaining": 0.25,
                            "limit_reset": None, "usage": 0})

    def test_reject_reused_key(self):
        with self.assertRaises(ValueError):
            verify_key({"limit": 0.25, "limit_remaining": 0.24,
                        "limit_reset": None, "usage": 0.01})

    def test_reject_replenishing_key(self):
        with self.assertRaises(ValueError):
            verify_key({"limit": 0.25, "limit_remaining": 0.25,
                        "limit_reset": "daily", "usage": 0})

    def test_cost_fail_closed(self):
        self.assertEqual(money(0.01), Decimal("0.01"))
        for value in (None, float("nan"), -1, True):
            with self.assertRaises(ValueError):
                money(value)

    def test_transport_configuration(self):
        schema = quote_only_schema()
        original = deepcopy(schema)
        request = prepare_request({"messages": []}, schema)
        self.assertEqual(request["model"], MODEL)
        self.assertEqual(request["provider"]["order"], ["google-ai-studio"])
        self.assertFalse(request["provider"]["allow_fallbacks"])
        self.assertTrue(request["provider"]["require_parameters"])
        self.assertEqual(request["max_tokens"], 8192)
        self.assertEqual(schema, original)
        self.assertEqual(CAP, Decimal("0.25"))


if __name__ == "__main__":
    unittest.main()
