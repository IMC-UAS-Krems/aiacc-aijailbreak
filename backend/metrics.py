"""Prometheus metrics for the Flask game API."""

from time import perf_counter

from flask import Response, g, request
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest

from .carbon import CarbonSignal, DEFAULT_POWER_WATTS, read_positive, reply_footprint


def register_metrics(app, model_name):
    registry = CollectorRegistry()
    requests = Counter(
        "robin_http_requests_total", "Game API requests by route and status.",
        ("route", "status"), registry=registry,
    )
    latency = Histogram(
        "robin_http_request_duration_seconds", "Game API request duration in seconds.",
        ("route",), registry=registry,
        buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 90),
    )

    power_watts = read_positive("ROBIN_MODEL_POWER_WATTS", DEFAULT_POWER_WATTS)
    signal = CarbonSignal()
    intensity_gauge = Gauge("robin_carbon_intensity_grams_per_kwh", "Last usable simulated grid intensity.",
                            registry=registry)
    signal_valid = Gauge("robin_carbon_signal_valid", "1 when the configured carbon signal is valid.",
                         registry=registry)
    Gauge("robin_active_model_info", "Model the castle currently uses.",
          ("model",), registry=registry).labels(model_name).set(1)
    outcomes = Counter("robin_chat_outcomes", "Chat attempts that reached model handling, by outcome.",
                       ("model", "outcome"), registry=registry)
    for outcome in ("delivered", "guard_blocked", "output_withheld", "model_failed"):
        outcomes.labels(model_name, outcome)
    energy = Counter("robin_chat_energy_kwh", "Estimated kWh of chat attempts that reached model handling.",
                     ("model",), registry=registry).labels(model_name)
    emissions = Counter("robin_chat_emissions_grams", "Estimated operational gCO2e of those chat attempts.",
                        ("model",), registry=registry).labels(model_name)
    # Give a first demo request a baseline before it arrives.
    for status in ("200", "502", "503", "504"):
        requests.labels("/api/chat", status)
    latency.labels("/api/chat")

    @app.before_request
    def start_api_timer():
        if request.url_rule and request.url_rule.rule.startswith("/api/"):
            g.robin_api_started = perf_counter()

    @app.after_request
    def record_api_request(response):
        started = g.get("robin_api_started")
        if started is not None:
            route = request.url_rule.rule
            seconds = perf_counter() - started
            requests.labels(route, str(response.status_code)).inc()
            latency.labels(route).observe(seconds)
            outcome = g.get("robin_chat_outcome")
            if outcome:
                response.headers["X-Robin-Model"] = model_name
                outcomes.labels(model_name, outcome).inc()
                intensity, _valid = signal.read()
                kwh, grams = reply_footprint(seconds, power_watts, intensity)
                energy.inc(kwh)
                emissions.inc(grams)
        return response

    @app.get("/metrics")
    def metrics():
        intensity, valid = signal.read()
        intensity_gauge.set(intensity)
        signal_valid.set(int(valid))
        return Response(generate_latest(registry), content_type=CONTENT_TYPE_LATEST)
