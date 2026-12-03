"""Carbon metric tests: the estimate itself, and what /metrics publishes."""
import re
import unittest
from unittest.mock import patch

from backend.app import create_app
from backend.carbon import reply_footprint
from backend.config import Settings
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


if __name__ == "__main__":
    unittest.main()