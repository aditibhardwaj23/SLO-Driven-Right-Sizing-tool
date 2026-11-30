"""Resource Analyzer: statistics over historical usage (Phase 5)."""
from math import isfinite
from statistics import mean, pstdev

from engine.config import EngineConfig


def percentile(values: list[float], pct: float) -> float:
    """Linear-interpolated percentile (pct from 0 to 100)."""
    if not values:
        raise ValueError("no values")
    data = sorted(values)
    if len(data) == 1:
        return float(data[0])
    rank = (pct / 100) * (len(data) - 1)
    low = int(rank)
    high = min(low + 1, len(data) - 1)
    return data[low] + (data[high] - data[low]) * (rank - low)


def _clean(values: list[float | None]) -> tuple[list[float], int]:
    cleaned = []
    dropped = 0
    for value in values:
        try:
            number = float(value)
        except (TypeError, ValueError):
            dropped += 1
            continue
        if not isfinite(number):
            dropped += 1
            continue
        cleaned.append(number)
    return cleaned, dropped


def summarize(
    values: list[float | None], pct: float = 95.0, min_samples: int | None = None
) -> dict:
    """Summarize a series, excluding missing and NaN samples."""
    cleaned, dropped = _clean(values)
    required = EngineConfig().min_samples if min_samples is None else min_samples
    count = len(cleaned)
    if not cleaned:
        return {
            "count": 0,
            "dropped": dropped,
            "no_data": True,
            "insufficient_data": True,
        }

    avg = mean(cleaned)
    deviation = pstdev(cleaned)
    p50 = percentile(cleaned, 50)
    p95 = percentile(cleaned, 95)
    p99 = percentile(cleaned, 99)
    peak = max(cleaned)
    return {
        "count": count,
        "dropped": dropped,
        "no_data": False,
        "insufficient_data": count < required,
        "min": min(cleaned),
        "mean": avg,
        "P50": p50,
        "P95": p95,
        "P99": p99,
        "max": peak,
        "peak": peak,
        # Keep the original result keys for existing callers.
        "avg": avg,
        "pct": percentile(cleaned, pct),
        "stdev": deviation,
        "variability": (deviation / avg) if avg else 0.0,
        "samples": count,
    }


def summarize_pods(
    pod_samples: dict[str, list[float | None]], min_samples: int | None = None
) -> dict:
    """Return each pod's P95 and the maximum pod P95; never aggregate by sum."""
    per_pod = {}
    for pod, values in pod_samples.items():
        result = summarize(values, min_samples=min_samples)
        per_pod[pod] = result["P95"] if not result["no_data"] else None

    available = {pod: p95 for pod, p95 in per_pod.items() if p95 is not None}
    if not available:
        return {"pods": per_pod, "max_p95": None, "max_pod": None, "no_data": True}
    max_pod = max(available, key=available.get)
    return {
        "pods": per_pod,
        "max_p95": available[max_pod],
        "max_pod": max_pod,
        "no_data": False,
    }


def analyze_collected_metrics(
    metrics: dict[str, list[dict]], config: EngineConfig = EngineConfig()
) -> dict[str, dict]:
    """Summarize collector range results by pod, and by route for latency.

    Collector values arrive as Prometheus matrix samples (`[timestamp, value]`)
    with numeric values encoded as strings. CPU cores are converted to millicores
    and memory bytes to MiB to match the optimizer's input units. OOM status is
    summarized as an observed flag, not an event count.
    """
    scales = {
        "cpu_usage_cores": 1000.0,
        "memory_working_set_bytes": 1 / (1024 * 1024),
    }
    analyzed = {}
    for name, series_list in metrics.items():
        group_labels = ("pod", "route") if name == "latency_percentile_ms" else ("pod",)
        grouped_values: dict[str, list[float]] = {}
        for series in series_list:
            labels = series.get("metric", {})
            group = "|".join(labels.get(label, "unknown") for label in group_labels)
            values = grouped_values.setdefault(group, [])
            for sample in series.get("values", []):
                if len(sample) < 2:
                    continue
                try:
                    value = float(sample[1]) * scales.get(name, 1.0)
                except (TypeError, ValueError):
                    continue
                if isfinite(value):
                    values.append(value)

        summaries = {}
        for group, values in grouped_values.items():
            if name == "last_termination_oom_killed":
                positive_samples = sum(value >= 1 for value in values)
                summaries[group] = {
                    "no_data": not values,
                    "samples": len(values),
                    "oom_observed": positive_samples > 0,
                    "positive_samples": positive_samples,
                }
            else:
                summaries[group] = summarize(
                    values, pct=config.percentile, min_samples=config.min_samples
                )

        analyzed[name] = {
            "by_group": summaries,
            "no_data": not any(not summary["no_data"] for summary in summaries.values()),
        }
    return analyzed
