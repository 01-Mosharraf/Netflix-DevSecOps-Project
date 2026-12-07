# Prometheus & Grafana Monitoring Guide (Task 10)

## 1. What Metrics Are Actually Available

Because `netflix-app` is a static React SPA served by `nginxinc/nginx-unprivileged` on port `8080`, it does **not** expose custom Node.js or application business metrics on `/metrics` by default (it exposes `/healthz` for Kubernetes probes).

Instead, real observability comes from two layers:

1. **Available Out-of-the-Box on EKS (`kube-prometheus-stack`):**
   - **Pod & Container Resource Metrics (cAdvisor / Kubelet):** `container_cpu_usage_seconds_total`, `container_memory_working_set_bytes`, `container_network_receive_bytes_total`, `container_network_transmit_bytes_total`.
   - **Deployment & Pod Lifecycle Metrics (`kube-state-metrics`):** `kube_deployment_spec_replicas`, `kube_deployment_status_replicas_available`, `kube_pod_status_phase`, `kube_pod_container_status_restarts_total`, `kube_pod_container_resource_limits`.
   - **Node Infrastructure Metrics (`node-exporter`):** Node CPU, memory, disk I/O, and network saturation.
2. **Optional HTTP Metrics (Nginx Exporter Sidecar):**
   - If per-route Nginx HTTP request rates (`nginx_http_requests_total`) and active connections are required, enable Nginx `stub_status` on `127.0.0.1:8081` and attach an `nginx/nginx-prometheus-exporter` sidecar exposing port `9113` (`/metrics`), which matches [`monitoring/prometheus/servicemonitor.yaml`](../monitoring/prometheus/servicemonitor.yaml).

---

## 2. Installing Prometheus & Grafana on Amazon EKS

Install `kube-prometheus-stack` via Helm:

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace
```

Apply the project's alerting rules and optional `ServiceMonitor`:

```bash
kubectl apply -f monitoring/prometheus/alert-rules.yaml
kubectl apply -f monitoring/prometheus/servicemonitor.yaml
```

Access Grafana privately via `kubectl port-forward` (avoid public exposure without SSO/TLS):

```bash
kubectl port-forward svc/kube-prometheus-stack-grafana -n monitoring 3000:80
```

Import [`monitoring/grafana/dashboards/netflix-eks-overview.json`](../monitoring/grafana/dashboards/netflix-eks-overview.json) into Grafana.

---

## 3. Local Monitoring Preview (`docker-compose`)

To validate Prometheus config loading and Grafana dashboard provisioning locally:

```bash
docker compose --profile monitoring up -d
```

- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3000` (credentials configured via `GF_ADMIN_USER` / `GF_ADMIN_PASSWORD` env vars; default `admin` / `change-me-local-only`)
