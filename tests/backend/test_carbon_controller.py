"""Carbon controller tests: model choice, and what is sent to Kubernetes."""
import tempfile
import unittest
from pathlib import Path

from scripts.carbon_controller import BIG_MODEL, SMALL_MODEL, choose_model, step


class FakeKubectl:
    def __init__(self):
        self.commands = []

    def __call__(self, command, check):
        self.commands.append(command)


class CarbonController(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.signal = Path(folder.name) / "carbon-signal.txt"
        self.kubectl = FakeKubectl()

    def test_clean_electricity_keeps_the_big_model(self):
        self.assertEqual(choose_model(120), BIG_MODEL)
        self.assertEqual(choose_model(300), BIG_MODEL)

    def test_dirty_electricity_switches_to_the_small_model(self):
        self.assertEqual(choose_model(450), SMALL_MODEL)

    def test_a_change_is_sent_to_kubernetes(self):
        self.signal.write_text("450\n")
        step(self.signal, (BIG_MODEL, 120.0), self.kubectl)
        command = self.kubectl.commands[0]
        self.assertIn("set", command)
        self.assertIn("deployment/robin-hoodie", command)
        self.assertIn(f"ROBIN_MODEL_NAME={SMALL_MODEL}", command)
        self.assertIn("ROBIN_CARBON_INTENSITY=450", command)

    def test_no_change_means_no_redeploy(self):
        self.signal.write_text("450")
        last = step(self.signal, None, self.kubectl)
        step(self.signal, last, self.kubectl)
        self.assertEqual(len(self.kubectl.commands), 1)

    def test_invalid_intensity_is_not_sent_to_kubernetes(self):
        for value in ["nan", "inf", "0", "-5"]:
            with self.subTest(value=value):
                self.signal.write_text(value)
                with self.assertRaises(ValueError):
                    step(self.signal, None, self.kubectl)
        self.assertEqual(self.kubectl.commands, [])

if __name__ == "__main__":
    unittest.main()       