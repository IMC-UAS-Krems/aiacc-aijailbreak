"""Reconcile a simulated carbon signal with the game running in Minikube."""

import argparse
from functools import partial
import json
import math
from pathlib import Path
import subprocess
import sys
import time

BIG_MODEL = "qwen2.5:1.5b"
SMALL_MODEL = "qwen2.5:0.5b"
THRESHOLD = 300  # gCO2e/kWh
SIMULATION = (120, 121, 450)
CONFIGMAP = "configmap/robin-carbon-signal"
DEPLOYMENT = "deployment/robin-hoodie"
CONTAINER = "robin-hoodie"


def choose_model(intensity, threshold=THRESHOLD):
    return SMALL_MODEL if intensity > threshold else BIG_MODEL


def kubectl(profile, *args):
    command = ["kubectl", "--context", profile, "-n", "default", "--request-timeout=10s", *args]
    return subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True, timeout=20).stdout


def positive(raw):
    value = float(raw)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"Expected a finite positive number, got {raw!r}")
    return value


def patch_signal(run, data):
    run("patch", CONFIGMAP, "--type=merge", "-p", json.dumps({"data": data}))


def step(read_signal, run):
    """Re-read actual cluster state so a restart or partially applied update can recover."""
    data = json.loads(run("get", CONFIGMAP, "-o", "json")).get("data", {})
    try:
        intensity = positive(read_signal())
    except (ValueError, OSError):
        if data.get("valid") != "0":
            patch_signal(run, {"valid": "0"})
        raise

    reading = str(intensity).removesuffix(".0")
    if data.get("intensity") != reading or data.get("valid", "1") != "1":
        patch_signal(run, {"intensity": reading, "valid": "1"})
        print(f"Published simulated intensity {intensity:g} gCO2e/kWh.", flush=True)

    deployment = json.loads(run("get", DEPLOYMENT, "-o", "json"))
    containers = deployment["spec"]["template"]["spec"]["containers"]
    container = next((item for item in containers if item["name"] == CONTAINER), None)
    if container is None:
        raise ValueError(f"{DEPLOYMENT} has no {CONTAINER} container")
    env = {item["name"]: item.get("value") for item in container.get("env", [])}
    model = choose_model(intensity)
    if env.get("ROBIN_MODEL_NAME", BIG_MODEL) != model:
        run("set", "env", DEPLOYMENT, "--containers", CONTAINER, f"ROBIN_MODEL_NAME={model}")
        print(f"Requested rollout to {model} at {intensity:g} gCO2e/kWh.", flush=True)
    return intensity, model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--signal", type=Path, default=Path("monitoring/carbon-signal.txt"),
                        help="text file containing simulated grid intensity in gCO2e/kWh")
    source.add_argument("--simulate", action="store_true", help="cycle automatically through 120, 121 and 450")
    parser.add_argument("--phase-seconds", type=positive, default=180,
                        help="seconds per automatic simulation phase (default: 180)")
    parser.add_argument("--every", type=positive, default=10, help="seconds between checks (default: 10)")
    parser.add_argument("--profile", default="minikube", help="Minikube kubectl context (default: minikube)")
    parser.add_argument("--once", action="store_true", help="reconcile once, print the result and exit")
    args = parser.parse_args()
    started = time.monotonic()
    run = partial(kubectl, args.profile)

    def read_signal():
        if args.simulate:
            phase = int((time.monotonic() - started) / args.phase_seconds)
            return SIMULATION[phase % len(SIMULATION)]
        return args.signal.read_text(encoding="utf-8-sig").strip()

    while True:
        try:
            intensity, model = step(read_signal, run)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            print(f"Carbon update failed: {error}", file=sys.stderr, flush=True)
            if args.once:
                return 1
        else:
            if args.once:
                print(f"Configured model {model}, simulated intensity {intensity:g} gCO2e/kWh.")
                return 0
        time.sleep(args.every)


if __name__ == "__main__":
    raise SystemExit(main())
