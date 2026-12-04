"""Carbon controller: switch the castle's AI model when the electricity gets dirty.

Every few seconds it reads a simulated carbon intensity from a file, picks the
model, and tells Kubernetes to use it. Kubernetes then redeploys the game with
the new setting by itself, and the carbon metric shows the change.
"""

import argparse
import math
import subprocess
import time
from pathlib import Path

BIG_MODEL = "qwen2.5:1.5b"    # better answers, more energy
SMALL_MODEL = "qwen2.5:0.5b"  # weaker answers, less energy
THRESHOLD = 300               # g CO2 per kWh; above this the electricity is dirty
KUBECTL = ["kubectl", "--context=minikube", "-n", "default"]
DEPLOYMENT = "deployment/robin-hoodie"


def choose_model(intensity, threshold=THRESHOLD):
    return SMALL_MODEL if intensity > threshold else BIG_MODEL


def read_intensity(path):
    intensity = float(Path(path).read_text().strip())
    if not math.isfinite(intensity) or intensity <= 0:
        raise ValueError(f"Carbon intensity must be a positive number, not {intensity}")
    return intensity


def step(signal_file, last, run):
    intensity = read_intensity(signal_file)
    wanted = (choose_model(intensity), intensity)
    if wanted != last:
        model = wanted[0]
        run(KUBECTL + ["set", "env", DEPLOYMENT,
                       f"ROBIN_MODEL_NAME={model}", f"ROBIN_CARBON_INTENSITY={intensity:g}"], check=True)
        print(f"Carbon intensity {intensity:g} g/kWh: the castle now uses {model}")
    return wanted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--signal", default="monitoring/carbon-signal.txt")
    parser.add_argument("--every", type=float, default=10, help="seconds between checks")
    parser.add_argument("--once", action="store_true", help="check one time and stop")
    args = parser.parse_args()
    last = None
    while True:
        last = step(args.signal, last, subprocess.run)
        if args.once:
            break
        time.sleep(args.every)


if __name__ == "__main__":
    main()