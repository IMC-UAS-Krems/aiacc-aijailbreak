
# Robin Hoodie — Kubernetes Monitoring Setup

This guide explains how to deploy Prometheus and Grafana for Robin Hoodie in a local Minikube Kubernetes cluster.

## Prerequisites

- Docker Desktop
- Minikube
- kubectl
- A running Robin Hoodie Kubernetes Deployment named `robin-hoodie`
- A working application metrics endpoint at `/metrics`, listening on port `8000`

The monitoring setup uses the configuration files in the `monitoring/` directory.

**Note:** This guide covers monitoring only. Deploy the Robin Hoodie application first, following the project's Kubernetes deployment instructions. The application must expose `/metrics` on port 8000.

## 1. Start the Kubernetes Cluster

```bash
minikube start
kubectl get deployments
```

Ensure the `robin-hoodie` Deployment exists and is ready.

If the application is not deployed, first build and load the application image and deploy Robin Hoodie using the project's application deployment instructions.

## 2. Create the Robin Hoodie Service

Check whether the Service exists:

```bash
kubectl get service robin-hoodie
```

If it does not exist, create it:

```bash
kubectl expose deployment robin-hoodie \
  --name=robin-hoodie \
  --port=8000 \
  --target-port=8000 \
  --type=ClusterIP
```

The internal application address becomes `http://robin-hoodie:8000`.

## 3. Deploy Prometheus

Create or update the Prometheus ConfigMap:

```bash
kubectl create configmap robin-prometheus-config \
  --from-file=prometheus.yml=monitoring/prometheus-k8s.yml \
  --dry-run=client -o yaml | kubectl apply -f -
```

Deploy Prometheus:

```bash
kubectl apply -f monitoring/prometheus-k8s-deployment.yaml
kubectl rollout status deployment/robin-prometheus --timeout=120s
```

Prometheus scrapes `robin-hoodie:8000/metrics` every five seconds.

## 4. Deploy Grafana

Create or update the Grafana datasource ConfigMap:

```bash
kubectl create configmap robin-grafana-datasource \
  --from-file=prometheus.yml=monitoring/grafana-datasource-k8s.yml \
  --dry-run=client -o yaml | kubectl apply -f -
```

Check whether the Grafana admin Secret already exists:

```bash
kubectl get secret robin-grafana-admin
```

If it does not exist, create it:

```bash
kubectl create secret generic robin-grafana-admin \
  --from-literal=admin-user=admin \
  --from-literal=admin-password="$(openssl rand -hex 16)"
```

Do not commit passwords or Secret values to Git.

Deploy Grafana:

```bash
kubectl apply -f monitoring/grafana-k8s-deployment.yaml
kubectl rollout status deployment/robin-grafana --timeout=120s
```

Grafana uses Prometheus at `http://robin-prometheus:9090`.

## 5. Open the Monitoring Interfaces

Run each command in a separate terminal.

### Robin Hoodie

```bash
kubectl port-forward service/robin-hoodie 8082:8000
```

Open http://localhost:8082.

### Prometheus

```bash
kubectl port-forward service/robin-prometheus 9091:9090
```

Open http://localhost:9091.

### Grafana

```bash
kubectl port-forward service/robin-grafana 3001:3000
```

Open http://localhost:3001.

Log in with the username `admin`.

Retrieve the Grafana admin password locally:

```bash
kubectl get secret robin-grafana-admin \
  -o jsonpath='{.data.admin-password}' | base64 --decode; echo
```

Do not paste the password into shared logs, screenshots, or chat messages.

**Note:** `robin-hoodie:8000` is an internal Kubernetes Service address. From the local computer, use the port-forwarded address `localhost:8082` instead.

## 6. Import the Grafana Dashboard

In Grafana:

1. Open **Dashboards**.
2. Select **New → Import**.
3. Upload `monitoring/robin-hoodie-grafana-k8s.json`.
4. Select the provisioned **Prometheus** datasource if prompted.
5. Click **Import**.

The dashboard contains four panels:

- Successful Chat Requests (HTTP 200 responses)
- Estimated CO₂e Emissions
- Simulated Grid Carbon Intensity
- Estimated Energy Consumption

The first panel counts HTTP 200 responses from `/api/chat`, which may include blocked requests. It does not necessarily count successful AI-generated answers.

Energy and emissions are estimates derived from configured assumptions, not physical measurements.

## 7. Verify Prometheus

Open the Prometheus query interface at http://localhost:9091.

To verify connectivity, run:

```promql
up{job="robin-hoodie"}
```

A value of `1` means Prometheus is successfully scraping Robin Hoodie.

### HTTP 200 Chat Responses

```promql
sum(robin_http_requests_total{route="/api/chat",status="200"})
```

### Estimated Energy Consumption

```promql
robin_chat_energy_kwh_total
```

### Estimated CO₂e Emissions

```promql
robin_chat_emissions_grams_total
```

### Simulated Grid Carbon Intensity

```promql
robin_carbon_intensity_grams_per_kwh
```

Energy and emissions counters may not appear until qualifying chat requests have been processed.

### Automated Monitoring Verification

The monitoring system can also be checked using the automated
verification script:

```bash
./scripts/check_monitoring_k8s.sh

## 8. Storage Limitations

The demonstration Prometheus and Grafana manifests currently use Kubernetes `emptyDir` volumes.

Their stored data can be lost when the Pods are replaced.

The Grafana dashboard JSON is committed to the repository so it can be imported again.

For longer-term monitoring, PersistentVolumeClaims should be configured to preserve Prometheus metrics and Grafana data.
