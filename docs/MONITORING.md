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
