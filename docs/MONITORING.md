# Prometheus monitoring

Flask publishes API request counts, HTTP status codes, and response times at `/metrics`. Prometheus reads the endpoint every five seconds.

## Run the demo

1. Build and deploy the monitoring branch to Minikube using the README's update steps.
2. Forward local port `8081` to the game pod:

   ```bash
   kubectl --context=minikube port-forward deployment/robin-hoodie 8081:8000
   ```

3. From the project folder in a separate terminal, start Prometheus:

   ```bash
   docker run --rm --name robin-prometheus -p 127.0.0.1:9090:9090 --mount "type=bind,src=$PWD/monitoring/prometheus.yml,dst=/etc/prometheus/prometheus.yml,readonly" prom/prometheus:v3.5.0
   ```

4. Open `http://127.0.0.1:9090/targets` and check that `robin-hoodie` is **UP**.
5. Open the Prometheus **Query** page and execute:

   ```promql
   sum(robin_http_requests_total{route="/api/chat"})
   ```

6. Send one message in the game at `http://127.0.0.1:8081/`. Wait five seconds after the reply, then execute the query again. The count should increase by one.

## Run Grafana locally

Keep Robin Hoodie and Prometheus running. Check that `robin-hoodie` shows **UP** on the [Prometheus Targets page](http://127.0.0.1:9090/targets).

1. On Docker Desktop, start Grafana in a separate terminal:

   ```bash
   docker run -d --name robin-grafana -p 127.0.0.1:3000:3000 -v robin-grafana-data:/var/lib/grafana grafana/grafana:12.4.3
   ```

   If you already created the container and it is stopped, run `docker start robin-grafana`.

2. Open [Grafana](http://127.0.0.1:3000/). On the first login, use `admin` for both the username and password. Set a new password if prompted.
3. Go to **Connections → Add new connection → Prometheus**. Set **Prometheus server URL** to `http://host.docker.internal:9090` and click **Save & test**.
4. Go to **Dashboards → New → Import**. Upload the dashboard JSON from the repo's [`monitoring` folder](../monitoring/) and select your Prometheus data source.
5. Open **Robin Hoodie Monitoring**. Send one chat message in the game, wait five seconds after the reply, and refresh Grafana. The chat count should increase by one.
