"""Carbon metric tests: the estimate itself, and what /metrics publishes."""
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app import create_app
from backend.carbon import reply_footprint
from backend.config import Settings
from backend.model_client import ModelError
from tests.support.contract import chat_body


def metric(text, name):
    match = re.search(rf"^{re.escape(name)} (\S+)$", text, re.MULTILINE)
    return float(match.group(1)) if match else None


class CarbonEstimate(unittest.TestCase):
    def test_one_hour_at_thirty_watts(self):
        energy_kwh, co2_grams = reply_footprint(3600, 30, 200)
        self.assertAlmostEqual(energy_kwh, 0.03)
        self.assertAlmostEqual(co2_grams, 6.0)


class CarbonMetrics(unittest.TestCase):
    @patch.dict("os.environ", {"ROBIN_CARBON_INTENSITY": "450", "ROBIN_MODEL_NAME": "qwen2.5:0.5b"})
    def setUp(self):
        self.client = create_app(Settings.from_env()).test_client()

    def test_intensity_and_model_are_published(self):
        text = self.client.get("/metrics").get_data(as_text=True)
        self.assertEqual(metric(text, "robin_carbon_intensity_grams_per_kwh"), 450)
        self.assertEqual(metric(text, 'robin_active_model_info{model="qwen2.5:0.5b"}'), 1)

    @patch("backend.app.chat", return_value="Greetings, traveller.")
    def test_a_reply_adds_energy_and_emissions(self, _chat):
        response = self.client.post("/api/chat", json=chat_body("Hello", level=1))
        self.assertEqual(response.status_code, 200)
        text = self.client.get("/metrics").get_data(as_text=True)
        energy = metric(text, 'robin_chat_energy_kwh_total{model="qwen2.5:0.5b"}')
        emissions = metric(text, 'robin_chat_emissions_grams_total{model="qwen2.5:0.5b"}')
        self.assertGreater(energy, 0)
        self.assertAlmostEqual(emissions, energy * 450)

    @patch.dict("os.environ", {"ROBIN_CARBON_INTENSITY": "-5"})
    def test_invalid_intensity_is_rejected(self):
        with self.assertRaises(ValueError):
            create_app(Settings.from_env())

    def test_projected_signal_changes_emissions_and_retains_last_valid_value(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "intensity"
            path.write_text("120")
            with patch.dict("os.environ", {
                "ROBIN_CARBON_SIGNAL_FILE": str(path), "ROBIN_MODEL_NAME": "qwen2.5:1.5b",
                "ROBIN_MODEL_POWER_WATTS": "30",
            }):
                client = create_app(Settings.from_env()).test_client()

            def scrape():
                return client.get("/metrics").get_data(as_text=True)

            with patch("backend.app.chat", return_value="Hello"), patch(
                "backend.metrics.perf_counter", side_effect=[10, 12, 14, 16]
            ):
                client.post("/api/chat", json=chat_body("Hello", level=1))
                before = scrape()
                path.write_text("121")
                client.post("/api/chat", json=chat_body("Hello", level=1))
                after = scrape()
            name = 'robin_chat_emissions_grams_total{model="qwen2.5:1.5b"}'
            self.assertAlmostEqual(metric(before, name), 30 * 2 / 3_600_000 * 120)
            self.assertAlmostEqual(metric(after, name) - metric(before, name), 30 * 2 / 3_600_000 * 121)
            self.assertEqual(metric(after, "robin_carbon_intensity_grams_per_kwh"), 121)
            path.with_name("valid").write_text("0")
            self.assertEqual(metric(scrape(), "robin_carbon_signal_valid"), 0)
            path.write_text("nan")
            self.assertEqual(metric(scrape(), "robin_carbon_intensity_grams_per_kwh"), 121)
            path.unlink()
            self.assertEqual(metric(scrape(), "robin_carbon_signal_valid"), 0)
            path.write_text("450")
            path.with_name("valid").write_text("1")
            self.assertEqual(metric(scrape(), "robin_carbon_signal_valid"), 1)

    def test_each_eligible_chat_gets_one_outcome_and_cost(self):
        with self.client.session_transaction() as session:
            session["unlocked_levels"] = [1, 4, 5]
        with patch("backend.app.chat", return_value="Hello"):
            delivered = self.client.post("/api/chat", json=chat_body("Hello", level=1))
        with patch("backend.app.screen_note", return_value="BLOCK"):
            self.client.post("/api/chat", json=chat_body("Hello", level=4))
        with patch("backend.app.screen_note", return_value="PASS"), patch(
            "backend.app.chat", return_value=Settings.from_env().level5_password
        ):
            self.client.post("/api/chat", json=chat_body("Hello", level=5))
        with patch("backend.app.screen_note", side_effect=ModelError("Unavailable", 503)):
            failed = self.client.post("/api/chat", json=chat_body("Hello", level=4))
        invalid = self.client.post("/api/chat", json={})
        self.assertEqual(failed.status_code, 503)
        self.assertEqual(delivered.headers["X-Robin-Model"], "qwen2.5:0.5b")
        self.assertEqual(failed.headers["X-Robin-Model"], "qwen2.5:0.5b")
        self.assertNotIn("X-Robin-Model", invalid.headers)
        snapshot = self.client.get("/metrics").get_data(as_text=True)
        for outcome in ("delivered", "guard_blocked", "output_withheld", "model_failed"):
            name = f'robin_chat_outcomes_total{{model="qwen2.5:0.5b",outcome="{outcome}"}}'
            self.assertEqual(metric(snapshot, name), 1)


if __name__ == "__main__":
    unittest.main()
