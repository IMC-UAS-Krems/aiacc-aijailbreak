"""Prometheus metrics for the Flask game API."""

from time import perf_counter

from flask import Response, g, request
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest


def register_metrics(app):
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

    @app.before_request
    def start_api_timer():
        if request.url_rule and request.url_rule.rule.startswith("/api/"):
            g.robin_api_started = perf_counter()

    @app.after_request
    def record_api_request(response):
        started = g.get("robin_api_started")
        if started is not None:
            route = request.url_rule.rule
            requests.labels(route, str(response.status_code)).inc()
            latency.labels(route).observe(perf_counter() - started)
        return response

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(registry), content_type=CONTENT_TYPE_LATEST)