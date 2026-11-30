# Project Tracker

Status: Not started / In progress / Done

| # | Phase | Key tasks | Status |
|---|---|---|---|
| 1 | Learning and concepts | Kubernetes basics, requests vs limits, Prometheus, VPA, SLOs, Locust | Done |
| 2 | Environment setup | Docker, kubectl, Kind, Helm, Python, Git repo | Done (tools available; `rightsizer` Kind cluster created) |
| 3 | Sample app and monitoring | Flask app, Dockerfile, deploy on Kind, Prometheus + Grafana | Done (Docker image built; container health/products/metrics and Kind `/health` returned HTTP 200; monitoring pods ready; Prometheus sample-app target is `up`, and `http_requests_total` returned data. Bash smoke script not run) |
| 4 | Metrics Collector | Query Prometheus for CPU, memory, throttling, latency, errors, OOM | Done (six range queries, unit tests, and live Prometheus collection verified; app route label collision and zero-error output fixed) |
| 5 | Resource Analyzer | Avg, P95, peaks, variability | Done (collector matrices become per-pod summaries and per-route latency; CPU converts to millicores, memory to MiB; tests and live smoke integration pass. Representative sizing data still requires Phase 8 load testing) |
| 6 | Optimization Engine | Formulas, margins, spikes, throttling, OOM, separate limits | Done (four independent request/limit calculations, configurable margins/floors, throttling headroom, OOM memory hold; tests pass; preview recorded separately from measured data) |
| 7 | SLO Validator | Latency, error rate, availability over a proper window | In progress (basic threshold checks; observation-window and sample-count validation remain) |
| 8 | Load testing with Locust | Test at 10/50/100/500 users, before and after | In progress (one 50-user, six-minute run saved locally as `results/phase8-smoke-summary.json`; checkout task produced expected empty-cart 400 failures and nine remote disconnects, so baseline needs a corrected rerun before SLO conclusions) |
| 9 | Dashboard | Current vs recommended, savings, validation status | Not started |
| 10 | AWS deployment | EC2/EKS, repeat tests, tear down to control cost | Not started |
| 11 | Testing and refinement | Tune margins, edge cases, repeatability | Not started |
| 12 | Documentation and presentation | README, diagrams, measured results | Not started |
