import io
import json
from contextlib import redirect_stderr
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch

from scripts.measure_chat import ask, benchmark, footprint


MODEL = "qwen2.5:1.5b"


class BenchChecks(unittest.TestCase):
    def query(self, model):
        response = io.BytesIO(json.dumps({"reply": "A ripe lemon is yellow."}).encode())
        response.headers = {"X-Robin-Model": model}
        response.status = 200
        opener = Mock()
        opener.open.return_value = response
        return ask(opener, "http://127.0.0.1:8080", MODEL, "What color is a ripe lemon?", r"\byellow\b", 5)

    def test_quality_and_model_identity(self):
        outcome, matched, seconds = self.query(MODEL)
        self.assertEqual(outcome, "delivered")
        self.assertTrue(matched)
        self.assertGreaterEqual(seconds, 0)
        with self.assertRaisesRegex(RuntimeError, "mismatched"):
            self.query("qwen2.5:0.5b")

    def test_timing_report_excludes_warmup_and_keeps_failures_in_attempt_count(self):
        args = SimpleNamespace(base_url="http://127.0.0.1:8080", model=MODEL, timeout=1,
                               rounds=1, meter="none")
        answers = [("delivered", True, 4), ("delivered", True, 0.1),
                   ("http_503", False, 0.1), ("delivered", False, 0.2), ("delivered", True, 0.3)]
        with patch("scripts.measure_chat.ask", side_effect=answers), patch(
            "scripts.measure_chat.time.monotonic", side_effect=[10, 11]
        ):
            report = benchmark(args)
        self.assertEqual(report["attempts"], 4)
        self.assertEqual(report["delivered"], 3)
        self.assertEqual(report["outcomes"], {"delivered": 3, "http_503": 1})
        self.assertEqual(report["warm_up_excluded_seconds"], 4)
        self.assertEqual(report["expected_word_matches"], 2)
        self.assertEqual(report["delivered_latency_p50_seconds"], 0.2)
        self.assertEqual(report["delivered_latency_p95_seconds"], 0.3)
        self.assertIsNone(report["footprint"])

    def test_footprint_scales_idle_and_allocates_the_batch(self):
        active = {"kwh": 0.03, "duration_seconds": 30}
        idle = {"kwh": 0.005, "duration_seconds": 15}
        result = footprint(active, idle, 4, 120, 0.2)
        self.assertEqual(result["status"], "estimated_above_idle")
        self.assertAlmostEqual(result["kwh_per_delivered_reply"], 0.005)
        self.assertAlmostEqual(result["operational_g_per_delivered_reply"], 0.6)
        self.assertAlmostEqual(result["sci_g_per_delivered_reply"], 0.65)
        self.assertIsNone(footprint(active, idle, 4, 120, None)["sci_g_per_delivered_reply"])

    def test_meter_report_uses_completed_trackers_and_matches_idle_duration(self):
        args = SimpleNamespace(base_url="http://127.0.0.1:8080", model=MODEL, timeout=1,
                               rounds=1, meter="codecarbon", country="HUN", intensity=120,
                               embodied_grams=None)
        active, idle = MagicMock(), MagicMock()
        for tracker, kwh in [(active, 0.00006), (idle, 0.00002)]:
            tracker.final_emissions_data = SimpleNamespace(energy_consumed=kwh, duration=4)
        with (
            patch("scripts.measure_chat.ask", return_value=("delivered", True, 1)),
            patch("scripts.measure_chat.time.monotonic", side_effect=[10, 14]),
            patch("scripts.measure_chat.host_tracker", side_effect=[active, idle]),
            patch("scripts.measure_chat.time.sleep") as sleep,
            patch("scripts.measure_chat.version", return_value="3.2.3"),
            redirect_stderr(io.StringIO()),
        ):
            report = benchmark(args)
        sleep.assert_called_once_with(4)
        for tracker in (active, idle):
            tracker.__exit__.assert_called_once()
        self.assertEqual(report["delivered"], 4)
        self.assertAlmostEqual(report["footprint"]["idle"]["mean_watts"], 18)
        self.assertAlmostEqual(report["footprint"]["operational_g_per_delivered_reply"], 0.0012)
        self.assertIsNone(report["footprint"]["sci_g_per_delivered_reply"])

    def test_unresolved_idle_and_zero_delivery_have_no_per_reply_result(self):
        active = {"kwh": 0.01, "duration_seconds": 30}
        idle = {"kwh": 0.003, "duration_seconds": 30}
        for sample, reference, delivered, status in (
            (active, active, 4, "workload_indistinguishable_from_idle"),
            (active, idle, 0, "no_delivered_replies"),
            ({"kwh": None}, idle, 1, "missing_or_zero_meter_reading"),
            ({"kwh": 0.01, "duration_seconds": 1}, idle, 4, "batch_too_short_for_three_meter_intervals"),
        ):
            result = footprint(sample, reference, delivered, 120, None)
            self.assertEqual(result["status"], status)
            self.assertIsNone(result["operational_g_per_delivered_reply"])
