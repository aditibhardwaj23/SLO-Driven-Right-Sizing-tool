"""SLO-aware resource recommendations; these values are never applied."""

import math

from engine.config import EngineConfig


def _usage(value: float, name: str) -> float:
    """Validate one non-negative usage measurement."""
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be a finite, non-negative value")
    return number


def _throttling_exceeded(cpu_throttling_pct: float | None, config: EngineConfig) -> bool:
    if cpu_throttling_pct is None:
        return False
    measured = _usage(cpu_throttling_pct, "cpu_throttling_pct")
    return measured > config.cpu_throttling_threshold_pct


def recommend_cpu_request_m(
    p95_cpu_m: float,
    config: EngineConfig = EngineConfig(),
    peak_cpu_m: float | None = None,
    cpu_throttling_pct: float | None = None,
) -> int:
    """Recommend CPU request from P95, increasing it when throttling is high."""
    p95 = _usage(p95_cpu_m, "p95_cpu_m")
    peak = p95 if peak_cpu_m is None else _usage(peak_cpu_m, "peak_cpu_m")
    value = p95 * (1 + config.margins.cpu)
    if _throttling_exceeded(cpu_throttling_pct, config):
        value = max(value, peak * (1 + config.cpu_throttling_extra_margin))
    return max(config.min_cpu_m, math.ceil(value))


def recommend_cpu_limit_m(
    peak_cpu_m: float,
    cpu_request_m: int | None = None,
    config: EngineConfig = EngineConfig(),
    cpu_throttling_pct: float | None = None,
) -> int:
    """Recommend CPU limit independently from the request, and never below it."""
    peak = _usage(peak_cpu_m, "peak_cpu_m")
    margin = config.margins.cpu_limit
    if _throttling_exceeded(cpu_throttling_pct, config):
        margin = max(margin, config.cpu_throttling_extra_margin)
    value = math.ceil(peak * (1 + margin))
    request_floor = config.min_cpu_m if cpu_request_m is None else cpu_request_m
    return max(config.min_cpu_m, request_floor, value)


def recommend_memory_request_mi(
    p95_memory_mi: float,
    config: EngineConfig = EngineConfig(),
    peak_memory_mi: float | None = None,
    oom_observed: bool = False,
) -> int | None:
    """Recommend memory request; defer if OOMKilled was observed in the window."""
    if oom_observed:
        return None
    p95 = _usage(p95_memory_mi, "p95_memory_mi")
    peak = p95 if peak_memory_mi is None else _usage(peak_memory_mi, "peak_memory_mi")
    value = max(p95 * (1 + config.margins.memory), peak)
    return max(config.min_memory_mi, math.ceil(value))


def recommend_memory_limit_mi(
    peak_memory_mi: float,
    memory_request_mi: int | None = None,
    config: EngineConfig = EngineConfig(),
    oom_observed: bool = False,
) -> int | None:
    """Recommend memory limit independently; defer both memory values after OOM."""
    if oom_observed:
        return None
    peak = _usage(peak_memory_mi, "peak_memory_mi")
    value = math.ceil(peak * (1 + config.margins.memory_limit))
    request_floor = config.min_memory_mi if memory_request_mi is None else memory_request_mi
    return max(config.min_memory_mi, request_floor, value)


def recommend_resources(
    p95_cpu_m: float,
    peak_cpu_m: float,
    p95_memory_mi: float,
    peak_memory_mi: float,
    cpu_throttling_pct: float | None = None,
    oom_observed: bool = False,
    config: EngineConfig = EngineConfig(),
) -> dict:
    """Return four independent recommendations and the safety conditions used.

    CPU request uses P95; CPU limit uses peak. Memory request uses the larger of
    P95 plus its margin and measured peak; memory limit uses peak plus its own
    margin. Any observed OOMKilled status defers both memory recommendations.
    """
    throttle_triggered = _throttling_exceeded(cpu_throttling_pct, config)
    cpu_request = recommend_cpu_request_m(
        p95_cpu_m, config, peak_cpu_m, cpu_throttling_pct
    )
    cpu_limit = recommend_cpu_limit_m(
        peak_cpu_m, cpu_request, config, cpu_throttling_pct
    )
    memory_request = recommend_memory_request_mi(
        p95_memory_mi, config, peak_memory_mi, oom_observed
    )
    memory_limit = recommend_memory_limit_mi(
        peak_memory_mi, memory_request, config, oom_observed
    )
    return {
        "cpu_request_m": cpu_request,
        "cpu_limit_m": cpu_limit,
        "memory_request_mi": memory_request,
        "memory_limit_mi": memory_limit,
        "safety_flags": {
            "cpu_throttling_threshold_exceeded": throttle_triggered,
            "memory_recommendation_deferred_for_oom": oom_observed,
        },
    }
