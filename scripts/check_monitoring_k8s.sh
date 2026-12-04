#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="${NAMESPACE:-default}"

echo "Checking Robin Hoodie Kubernetes monitoring..."

# Check deployments
for app in robin-hoodie robin-prometheus robin-grafana; do
    echo "Checking deployment: $app"
    kubectl -n "$NAMESPACE" rollout status \
        "deployment/$app" --timeout=30s
done

# Check services
for service in robin-hoodie robin-prometheus robin-grafana; do
    echo "Checking service: $service"
    kubectl -n "$NAMESPACE" get service "$service" -o name
done

# Check application metrics
echo "Checking Robin Hoodie metrics..."

kubectl -n "$NAMESPACE" exec deployment/robin-hoodie -- \
    python -c '
import urllib.request

with urllib.request.urlopen(
    "http://robin-hoodie:8000/metrics", timeout=5
) as response:
    metrics = response.read().decode()

assert "robin_carbon_intensity_grams_per_kwh" in metrics
print("Metrics endpoint: OK")
'

# Check Prometheus target
echo "Checking Prometheus..."

kubectl -n "$NAMESPACE" exec deployment/robin-hoodie -- \
    python -c '
import json
import urllib.request

url = "http://robin-prometheus:9090/api/v1/targets"

with urllib.request.urlopen(url, timeout=5) as response:
    data = json.load(response)

healthy = any(
    target["labels"].get("job") == "robin-hoodie"
    and target["health"] == "up"
    for target in data["data"]["activeTargets"]
)

if not healthy:
    raise SystemExit("Prometheus target is not UP")

print("Prometheus target: UP")
'

echo "All Kubernetes monitoring checks passed!"
