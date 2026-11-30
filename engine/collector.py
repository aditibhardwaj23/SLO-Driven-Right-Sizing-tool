"""Prometheus metrics collector for the sample application and its container."""

import json
from typing import Any

import requests

from engine.config import EngineConfig


def _result(payload: dict[str, Any], operation: str) -> list[dict[str, Any]]:
    """Validate a Prometheus API response and return its result series."""
    if payload.get("status") != "success":
        details = payload.get("error", payload)
        raise RuntimeError(f"Prometheus {operation} failed: {details}")
    try:
        return payload["data"]["result"]
    except (KeyError, TypeError) as exc:
        raise RuntimeError(f"Prometheus {operation} returned an invalid response") from exc


def query(config: EngineConfig, promql: str) -> list[dict[str, Any]]:
    """Run an instant query and return the Prometheus result series."""
    response = requests.get(
        f"{config.prometheus_url.rstrip('/')}/api/v1/query",
        params={"query": promql},
        timeout=10,
    )
    response.raise_for_status()
    return _result(response.json(), "query")


def query_range(
    config: EngineConfig,
    promql: str,
    start: float,
    end: float,
    step: str | None = None,
) -> list[dict[str, Any]]:
    """Run a range query; timestamps are Unix seconds and results are raw series."""
    response = requests.get(
        f"{config.prometheus_url.rstrip('/')}/api/v1/query_range",
        params={
            "query": promql,
            "start": start,
            "end": end,
            "step": step or config.prometheus_step,
        },
        timeout=30,
    )
    response.raise_for_status()
    return _result(response.json(), "range query")


def _label(value: str) -> str:
    """Quote a PromQL label value using JSON string escaping."""
    return json.dumps(value)


def build_metric_queries(
    config: EngineConfig = EngineConfig(), rate_window: str | None = None
) -> dict[str, str]:
    """Build namespaced PromQL queries for the six collector signals.

    CPU is returned in cores, memory in bytes, throttling and errors in percent,
    and the configured latency percentile in milliseconds. OOMKilled is a kube-state-metrics gauge for
    the most recently terminated container, not a count of OOM events in a range.
    """
    window = rate_window or config.prometheus_rate_window
    namespace = _label(config.namespace)
    container = _label(config.container_name)
    container_selector = f'namespace={namespace},container={container}'
    app_selector = f'namespace={namespace}'

    cpu = (
        "sum by (namespace, pod, container) "
        f"(rate(container_cpu_usage_seconds_total{{{container_selector}}}[{window}]))"
    )
    memory = (
        "max by (namespace, pod, container) "
        f"(container_memory_working_set_bytes{{{container_selector}}})"
    )
    throttling = (
        "100 * sum by (namespace, pod, container) "
        f"(rate(container_cpu_cfs_throttled_periods_total{{{container_selector}}}[{window}])) "
        "/ sum by (namespace, pod, container) "
        f"(rate(container_cpu_cfs_periods_total{{{container_selector}}}[{window}]))"
    )
    quantile = config.percentile / 100
    latency = (
        f"1000 * histogram_quantile({quantile:g}, "
        "sum by (namespace, pod, route, le) "
        f"(rate(http_request_duration_seconds_bucket{{{app_selector}}}[{window}])))"
    )
    total_requests = (
        "sum by (namespace, pod) "
        f"(rate(http_requests_total{{{app_selector}}}[{window}]))"
    )
    server_errors = (
        "sum by (namespace, pod) "
        f"(rate(http_requests_total{{{app_selector},status=~\"5..\"}}[{window}]))"
    )
    errors = f"100 * (({server_errors}) or (0 * ({total_requests}))) / ({total_requests})"
    oom_kills = (
        "(kube_pod_container_status_last_terminated_reason"
        f'{{namespace={namespace},container={container},reason="OOMKilled"}} == 1) '
        f"or on (namespace, pod, container) (0 * kube_pod_container_info{{{container_selector}}})"
    )
    return {
        "cpu_usage_cores": cpu,
        "memory_working_set_bytes": memory,
        "cpu_throttled_periods_pct": throttling,
        "latency_percentile_ms": latency,
        "http_5xx_error_rate_pct": errors,
        "last_termination_oom_killed": oom_kills,
    }


def collect_metrics(
    config: EngineConfig,
    start: float,
    end: float,
    step: str | None = None,
    rate_window: str | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Collect each signal as a Prometheus range result keyed by metric name.

    The result values retain Prometheus' matrix format (`metric` labels and
    timestamp/value pairs) so the analyzer can preserve pod and route identity.
    """
    return {
        name: query_range(config, promql, start, end, step)
        for name, promql in build_metric_queries(config, rate_window).items()
    }
