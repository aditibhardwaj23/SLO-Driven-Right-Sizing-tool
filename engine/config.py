"""All tunable numbers live here. Do not hardcode them elsewhere."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Margins:
    cpu: float = 0.20          # CPU request headroom over P95
    memory: float = 0.25       # memory request headroom over P95
    cpu_limit: float = 0.50    # CPU limit headroom over observed peak
    memory_limit: float = 0.50  # memory limit headroom over observed peak


@dataclass(frozen=True)
class SLOTargets:
    p95_latency_ms: float = 200.0     # must stay below
    error_rate_pct: float = 1.0       # must stay below
    availability_pct: float = 99.9    # must stay at or above


@dataclass(frozen=True)
class EngineConfig:
    prometheus_url: str = "http://localhost:9090"
    namespace: str = "default"
    container_name: str = "sample-app"
    prometheus_rate_window: str = "5m"
    prometheus_step: str = "30s"
    cpu_throttling_threshold_pct: float = 5.0
    cpu_throttling_extra_margin: float = 0.25
    margins: Margins = field(default_factory=Margins)
    slo: SLOTargets = field(default_factory=SLOTargets)
    percentile: float = 95.0
    min_samples: int = 5  # starting heuristic, not measured
    min_cpu_m: int = 50          # never recommend below this
    min_memory_mi: int = 64
