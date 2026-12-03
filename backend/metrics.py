"""Prometheus metrics for the Flask game API."""

from time import perf_counter

from flask import Response, g, request
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest

from .carbon import DEFAULT_INTENSITY, DEFAULT_POWER_WATTS, read_positive, reply_footprint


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

    # Carbon metric: what the castle runs on, and the estimated cost of each reply.
    power_watts = read_positive("ROBIN_MODEL_POWER_WATTS", DEFAULT_POWER_WATTS)
    intensity = read_positive("ROBIN_CARBON_INTENSITY", DEFAULT_INTENSITY)
    Gauge("robin_carbon_intensity_grams_per_kwh", "Simulated grid carbon intensity.",
          registry=registry).set(intensity)
    Gauge("robin_active_model_info", "Model the castle currently uses.",
          ("model",), registry=registry).labels(model_name).set(1)
    energy = Counter("robin_chat_energy_kwh", "Estimated energy of castle replies.",
                     ("model",), registry=registry)
    emissions = Counter("robin_chat_emissions_grams", "Estimated CO2 of castle replies.",
                    ("model",), registry=registry)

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
            if route == "/api/chat" and response.status_code == 200:
                kwh, grams = reply_footprint(seconds, power_watts, intensity)
                energy.labels(model_name).inc(kwh)
                emissions.labels(model_name).inc(grams)
        return response

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(registry), content_type=CONTENT_TYPE_LATEST)