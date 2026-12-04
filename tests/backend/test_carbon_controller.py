"""Reconcile against a simulated Kubernetes ConfigMap and Deployment."""

import json
import subprocess
import unittest

from scripts.carbon_controller import BIG_MODEL, CONFIGMAP, CONTAINER, DEPLOYMENT, SMALL_MODEL, step


class FakeCluster:
    def __init__(self):
        self.data = {"intensity": "120"}
        self.model = BIG_MODEL
        self.revisions = 0
        self.publications = 0
        self.fail_next_rollout = False

    def kubectl(self, *args):
        if args == ("get", CONFIGMAP, "-o", "json"):
            return json.dumps({"data": self.data})
        if args == ("get", DEPLOYMENT, "-o", "json"):
            env = [{"name": "ROBIN_MODEL_NAME", "value": self.model}] if self.model else []
            spec = {"containers": [{"name": CONTAINER, "env": env}]}
            return json.dumps({"spec": {"template": {"spec": spec}}})
        if args[:4] == ("patch", CONFIGMAP, "--type=merge", "-p"):
            self.data.update(json.loads(args[4])["data"])
            self.publications += 1
            return ""
        if args[:5] == ("set", "env", DEPLOYMENT, "--containers", CONTAINER):
            if self.fail_next_rollout:
                self.fail_next_rollout = False
                raise subprocess.CalledProcessError(1, args)
            name, self.model = args[5].split("=", 1)
            assert name == "ROBIN_MODEL_NAME"
            self.revisions += 1
            return ""
        raise AssertionError(f"Unexpected kubectl arguments: {args}")


class CarbonController(unittest.TestCase):
    def setUp(self):
        self.cluster = FakeCluster()

    def reading(self, value):
        return step(lambda: value, self.cluster.kubectl)

    def test_numeric_changes_publish_without_rolling_inside_a_tier(self):
        self.reading("120")
        self.assertEqual(self.cluster.publications, 0)
        self.reading("121")
        self.reading("121.0")
        self.assertEqual(self.cluster.publications, 1)
        self.assertEqual(self.cluster.data["intensity"], "121")
        self.assertEqual(self.cluster.revisions, 0)

    def test_crossings_and_unchanged_polls(self):
        for reading in (120, 300, 301, 450, 450, 120):
            self.reading(reading)
            self.assertEqual(self.cluster.model, SMALL_MODEL if reading > 300 else BIG_MODEL)
        self.assertEqual(self.cluster.revisions, 2)

    def test_invalid_signal_preserves_last_valid_number_and_model(self):
        self.reading(450)
        for raw in ("unknown", "nan", "-5", "0", "inf"):
            with self.assertRaises(ValueError):
                self.reading(raw)
        self.assertEqual(self.cluster.model, SMALL_MODEL)
        self.assertEqual(self.cluster.data, {"intensity": "450", "valid": "0"})
        self.assertEqual(self.cluster.publications, 2)
        self.reading(450)
        self.assertEqual(self.cluster.data["valid"], "1")
        self.assertEqual(self.cluster.revisions, 1)

    def test_missing_source_marks_reading_invalid(self):
        def missing():
            raise FileNotFoundError("missing signal")
        with self.assertRaises(FileNotFoundError):
            step(missing, self.cluster.kubectl)
        self.assertEqual(self.cluster.data, {"intensity": "120", "valid": "0"})
        self.assertEqual(self.cluster.revisions, 0)

    def test_partial_apply_retry_and_subsequent_rollback_reconcile(self):
        self.cluster.fail_next_rollout = True
        with self.assertRaises(subprocess.CalledProcessError):
            self.reading(450)
        self.assertEqual(self.cluster.data["intensity"], "450")
        self.assertEqual(self.cluster.model, BIG_MODEL)
        self.reading(450)
        self.assertEqual(self.cluster.model, SMALL_MODEL)
        self.cluster.model = BIG_MODEL  # A release rollback restored a previous template.
        self.reading(450)
        self.assertEqual(self.cluster.model, SMALL_MODEL)
        self.assertEqual(self.cluster.publications, 1)
        self.assertEqual(self.cluster.revisions, 2)

    def test_absent_model_environment_means_default(self):
        self.cluster.model = None
        self.reading(120)
        self.assertEqual(self.cluster.revisions, 0)


if __name__ == "__main__":
    unittest.main()
