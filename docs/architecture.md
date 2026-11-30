# Architecture

```
Locust (traffic) --> sample-app Pods (Kind / EKS)
                          |
                     Prometheus  <-- cAdvisor / kube-state-metrics (CPU, memory, throttling, OOM)
                          |         <-- sample-app /metrics (latency, errors, request rate)
                   Python engine: collector -> analyzer -> optimizer
                          |
                     SLO validator  <-- Locust before/after runs
                          |
                      Dashboard (Grafana + Python results)
```

## Components

- **Sample app**: Flask TechStore, served by gunicorn. Exposes `/metrics`.
- **Collector**: queries the Prometheus HTTP API.
- **Analyzer**: percentiles, peaks, variability.
- **Optimizer**: recommended CPU/memory requests (limits evaluated separately).
- **SLO validator**: pass/fail against latency, error-rate and availability targets.
- **Locust**: generates load, before and after applying candidate resources.

## Design rules

- The tool recommends; it does not modify production resources.
- CPU request, CPU limit, memory request and memory limit are four separate values.
- SLOs are checked over a meaningful window with enough requests.

## Collector output

`engine.collector.build_metric_queries()` builds namespaced PromQL for CPU usage
(cores), working-set memory (bytes), CPU throttling (percent), configured latency percentile
(milliseconds), HTTP 5xx rate (percent), and the last container termination
reason when it is OOMKilled. `collect_metrics()` runs these as range queries and
returns Prometheus series with their labels and timestamp/value pairs, retaining
pod and route identity for the analyzer. `analyze_collected_metrics()` converts
the range results into numeric summaries, converts CPU to millicores and memory
to MiB, and keeps latency summaries separate by route. The app calls its route
label `route` to avoid Prometheus replacing it with the scrape target's `endpoint` label.

The OOM signal uses kube-state-metrics' last-termination-reason gauge. It can
identify a container whose latest termination was OOMKilled, but it is not a
historical count of OOM events. HTTP error rate counts 5xx responses; availability
is not inferred because request metrics cannot reveal downtime when no requests
arrive.
