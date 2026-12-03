"""Carbon metric: estimate the energy and CO2 of each castle reply.

The model runs in Ollama outside the game container, so a tool inside the
container (such as CodeCarbon) cannot see its energy. We therefore use the
same simple estimate CodeCarbon falls back to when it has no power sensor:
energy = power x time, and emissions = energy x carbon intensity.
"""

import math
import os

DEFAULT_POWER_WATTS = 30.0  # assumed laptop power while the model answers
DEFAULT_INTENSITY = 120.0   # simulated grid carbon intensity, g CO2 per kWh


def read_positive(name, default):
    value = float(os.getenv(name, default))
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive number")
    return value


def reply_footprint(seconds, power_watts, intensity):
    energy_kwh = power_watts * seconds / 3_600_000
    return energy_kwh, energy_kwh * intensity