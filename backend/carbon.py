"""Operational estimates using an assumed power draw and simulated grid intensity."""

import math
import os
from pathlib import Path
from threading import Lock

DEFAULT_POWER_WATTS = 30.0  # assumed laptop power while the model answers
DEFAULT_INTENSITY = 120.0   # simulated grid carbon intensity, g CO2 per kWh


def positive_number(raw, name):
    value = float(raw)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive number")
    return value


def read_positive(name, default):
    return positive_number(os.getenv(name, default), name)


class CarbonSignal:
    """Read the ConfigMap projection on demand, retaining the last usable value."""

    def __init__(self):
        self.value = read_positive("ROBIN_CARBON_INTENSITY", DEFAULT_INTENSITY)
        path = os.getenv("ROBIN_CARBON_SIGNAL_FILE")
        self.path = Path(path) if path else None
        self.lock = Lock()

    def read(self):
        if self.path is None:
            return self.value, True
        with self.lock:
            try:
                # The controller preserves the last valid number on input failure.
                value = positive_number(self.path.read_text().strip(), "carbon intensity")
                try:
                    valid = self.path.with_name("valid").read_text().strip() == "1"
                except FileNotFoundError:
                    valid = True  # A freshly seeded ConfigMap has only the intensity.
            except (OSError, ValueError):
                return self.value, False
            self.value = value
            return value, valid


def reply_footprint(seconds, power_watts, intensity):
    energy_kwh = power_watts * seconds / 3_600_000
    return energy_kwh, energy_kwh * intensity
