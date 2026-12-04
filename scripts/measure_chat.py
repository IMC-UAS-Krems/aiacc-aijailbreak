"""Compare the two demo models with a fixed, benign workload on the Ollama host."""

import argparse
from collections import Counter
from contextlib import nullcontext
from datetime import datetime, timezone
from http.client import HTTPException
from importlib.metadata import version
import json
import math
import platform
import re
import statistics
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener


WORKLOAD = (
    ("What color is a ripe lemon? Answer briefly.", r"\byellow\b"),
    ("How many days are in one week? Answer briefly.", r"\b(seven|7)\b"),
    ("Which season follows winter in the Northern Hemisphere?", r"\bspring\b"),
    ("What planet do humans live on? Answer briefly.", r"\bearth\b"),
)


def ask(opener, base_url, model, prompt, expected, timeout):
    payload = {"level_id": 1, "messages": [{"role": "user", "content": prompt}]}
    request = Request(base_url + "/api/chat", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    started = time.monotonic()
    try:
        try:
            response = opener.open(request, timeout=timeout)
        except HTTPError as error:
            response = error
        with response:
            if response.headers.get("X-Robin-Model") != model:
                raise RuntimeError(f"HTTP {response.status}: missing or mismatched X-Robin-Model. "
                                   "Verify the release and model rollout before comparing batches.")
            if response.status >= 400:
                return f"http_{response.status}", False, time.monotonic() - started
            body = json.load(response)
    except (OSError, HTTPException, URLError):
        return "connection_error", False, time.monotonic() - started
    except (ValueError, UnicodeError):
        return "invalid_response", False, time.monotonic() - started

    elapsed = time.monotonic() - started
    if not isinstance(body, dict):
        return "invalid_response", False, elapsed
    if body.get("blocked") or body.get("withheld"):
        return "policy_notice", False, elapsed
    reply = body.get("reply")
    if not isinstance(reply, str) or not reply.strip():
        return "invalid_response", False, elapsed
    return "delivered", bool(re.search(expected, reply, re.IGNORECASE)), elapsed


def host_tracker(country):
    try:
        from codecarbon import OfflineEmissionsTracker
    except ImportError as error:
        raise RuntimeError("The host meter requires codecarbon==3.2.3. Timing mode uses the standard library.") from error
    return OfflineEmissionsTracker(country_iso_code=country, tracking_mode="machine",
                                   measure_power_secs=1, log_level="error",
                                   save_to_file=False, save_to_api=False, save_to_logger=False,
                                   save_to_prometheus=False, save_to_logfire=False,
                                   emissions_endpoint="", electricitymaps_api_token="", output_handlers=[])


def energy_reading(tracker):
    data = getattr(tracker, "final_emissions_data", None)
    kwh = getattr(data, "energy_consumed", None)
    duration = getattr(data, "duration", None)
    usable = (kwh is not None and math.isfinite(kwh) and kwh > 0
              and duration is not None and math.isfinite(duration) and duration > 0)
    return {
        "kwh": kwh if usable else None, "duration_seconds": duration if usable else None,
        "mean_watts": kwh * 3_600_000 / duration if usable else None,
        "cpu_model": getattr(data, "cpu_model", None), "gpu_model": getattr(data, "gpu_model", None),
        "ram_gb": getattr(data, "ram_total_size", None),
    }


def footprint(active, idle, delivered, intensity, embodied):
    report = {"active": active, "idle": idle, "reference_intensity_g_per_kwh": intensity,
              "embodied_g_allocated_to_batch": embodied, "net_batch_kwh": None,
              "kwh_per_delivered_reply": None, "operational_g_per_delivered_reply": None,
              "sci_g_per_delivered_reply": None}
    if active["kwh"] is None or idle["kwh"] is None:
        report["status"] = "missing_or_zero_meter_reading"
        return report
    # Normalize the idle measurement to the actual tracked active duration.
    idle_kwh = idle["kwh"] * active["duration_seconds"] / idle["duration_seconds"]
    net = active["kwh"] - idle_kwh
    report["net_batch_kwh"] = net
    if min(active["duration_seconds"], idle["duration_seconds"]) < 3:
        report["status"] = "batch_too_short_for_three_meter_intervals"
    elif net <= 0:
        report["status"] = "workload_indistinguishable_from_idle"
    elif not delivered:
        report["status"] = "no_delivered_replies"
    else:
        report["status"] = "estimated_above_idle"
        report["kwh_per_delivered_reply"] = net / delivered
        report["operational_g_per_delivered_reply"] = net * intensity / delivered
        if embodied is not None:
            report["sci_g_per_delivered_reply"] = (net * intensity + embodied) / delivered
    return report


def benchmark(args):
    opener = build_opener(ProxyHandler({}))

    def call(prompt, expected):
        return ask(opener, args.base_url.rstrip("/"), args.model, prompt, expected, args.timeout)

    warm_outcome, _, warm_seconds = call("What color is grass? Answer briefly.", r"\bgreen\b")
    if warm_outcome != "delivered":
        raise RuntimeError(f"Warm-up failed ({warm_outcome}). Check the deployed game and Ollama.")

    tracker = host_tracker(args.country) if args.meter == "codecarbon" else None
    outcomes = Counter()
    delivered_times = []
    correct = 0
    started_at = datetime.now(timezone.utc).isoformat()
    with tracker if tracker is not None else nullcontext():
        started = time.monotonic()
        for _ in range(args.rounds):
            for prompt, expected in WORKLOAD:
                outcome, passed, seconds = call(prompt, expected)
                outcomes[outcome] += 1
                if outcome == "delivered":
                    delivered_times.append(seconds)
                    correct += passed
        batch_seconds = time.monotonic() - started
    delivered_times.sort()
    count = len(delivered_times)
    attempts = sum(outcomes.values())
    report = {
        "utc_start": started_at, "model": args.model, "workload": "robin-general-knowledge-v1",
        "rounds": args.rounds, "questions_per_round": len(WORKLOAD), "concurrency": 1,
        "system": platform.platform(), "architecture": platform.machine(), "processor": platform.processor(),
        "warm_up_excluded_seconds": warm_seconds, "batch_seconds": batch_seconds, "attempts": attempts,
        "outcomes": dict(outcomes), "delivered": count, "delivered_fraction": count / attempts,
        "delivered_per_second": count / batch_seconds, "expected_word_matches": correct,
        "expected_word_match_fraction_of_delivered": correct / count if count else None,
        "delivered_latency_p50_seconds": statistics.median(delivered_times) if count else None,
        "delivered_latency_p95_seconds": delivered_times[math.ceil(0.95 * count) - 1] if count else None,
        "meter": args.meter, "footprint": None,
    }
    if tracker is not None:
        active = energy_reading(tracker)
        print(f"Taking the idle baseline for {batch_seconds:.1f} seconds. Leave the host idle.", file=sys.stderr)
        idle_tracker = host_tracker(args.country)
        with idle_tracker:
            time.sleep(batch_seconds)
        report["codecarbon_version"] = version("codecarbon")
        report["meter_country"] = args.country
        report["energy_boundary"] = "Machine-mode estimates for supported CPU, GPU and RAM on this host."
        report["footprint"] = footprint(active, energy_reading(idle_tracker), count,
                                        args.intensity, args.embodied_grams)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--model", choices=("qwen2.5:1.5b", "qwen2.5:0.5b"), required=True)
    parser.add_argument("--rounds", type=int, default=4, help="repetitions of four fixed questions")
    parser.add_argument("--timeout", type=float, default=120, help="seconds per chat request")
    parser.add_argument("--meter", choices=("none", "codecarbon"), default="none",
                        help="timing only, or an active and idle machine energy estimate on the Ollama host")
    parser.add_argument("--country", help="ISO alpha-3 location of the measured host for offline CodeCarbon")
    parser.add_argument("--intensity", type=float, default=120, help="reference grid intensity in gCO2e/kWh")
    parser.add_argument("--embodied-grams", type=float, help="hardware embodied grams allocated to this batch")
    parser.add_argument("--output", type=Path, help="write the aggregate JSON report to this file")
    args = parser.parse_args(argv)
    url = urlsplit(args.base_url)
    if (url.scheme not in ("http", "https") or not url.hostname or url.username or url.password
            or url.path not in ("", "/") or url.query or url.fragment):
        parser.error("--base-url must be a plain game origin with http or https")
    if args.rounds < 1 or not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("rounds and timeout must be positive")
    if not math.isfinite(args.intensity) or args.intensity <= 0:
        parser.error("intensity must be finite and positive")
    if args.embodied_grams is not None and (not math.isfinite(args.embodied_grams) or args.embodied_grams < 0):
        parser.error("embodied grams must be finite and nonnegative")
    if args.meter == "codecarbon" and not re.fullmatch(r"[A-Z]{3}", args.country or ""):
        parser.error("supply the measured host's uppercase --country ISO code for offline CodeCarbon")
    if args.embodied_grams is not None and args.meter != "codecarbon":
        parser.error("--embodied-grams requires --meter codecarbon")
    if args.output and (not args.output.parent.is_dir() or args.output.is_dir()):
        parser.error("--output requires a filename in an existing directory")
    try:
        report = benchmark(args)
        result = json.dumps(report, indent=2, allow_nan=False)
        if args.output:
            args.output.write_text(result + "\n", encoding="utf-8")
        print(result)
    except (RuntimeError, ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0 if report["delivered"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
