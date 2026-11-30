# Local monitoring on Kind

The files here configure the `kube-prometheus-stack` Helm chart and tell Prometheus to scrape the sample app. They were installed on the local Kind cluster and the sample-app target was verified as healthy with a live `http_requests_total` query.

## Install

From the repository root, with Kind and Helm available and the `rightsizer` cluster running:

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack \
  -n monitoring --create-namespace -f monitoring/kube-prometheus-stack-values.yaml
kubectl apply -f monitoring/sample-app-servicemonitor.yaml
kubectl -n monitoring get svc
kubectl -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090
```

Open Prometheus at <http://localhost:9090> and check **Status > Targets** for the `sample-app` target. The ServiceMonitor selects the `app: sample-app` Service label, uses its `http` named port, and looks in the `default` namespace. These match the current `k8s/service.yaml`. The local verification found this target `up` with no scrape error.

## Queries to verify

Run these in the Prometheus expression browser after generating requests to the app. The selectors use the container name `sample-app` from `k8s/deployment.yaml`.

```promql
sum(rate(http_requests_total[1m])) by (route)
```

```promql
histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[1m])) by (le, route))
```

```promql
sum(rate(container_cpu_usage_seconds_total{pod=~"sample-app.*", container="sample-app"}[1m]))
```

```promql
container_memory_working_set_bytes{pod=~"sample-app.*", container="sample-app"}
```

The app exports request rate and latency histogram metrics. The app uses a `route` label so Prometheus' scrape target `endpoint` label cannot overwrite it. CPU and memory metrics are supplied by Kubernetes/cAdvisor. A live query returned `http_requests_total`; the other example queries are available for continued collector work.

The engine collector uses the sample app container name from `EngineConfig`, the
configured namespace, and the configured rate window and query step. It expects
Prometheus to scrape the app with Kubernetes `namespace` and `pod` target labels.
The OOM result is a last-termination-reason gauge and should not be read as an
event count.

## Grafana

Grafana is installed by the same chart. Its memory limit is set to 512 MiB after the initial 256 MiB limit caused an OOM kill. The generated admin password is stored in the `monitoring-grafana` Secret; do not commit the password or other credentials.
