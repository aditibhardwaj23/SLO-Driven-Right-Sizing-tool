# Resource recommendation algorithm (Phase 6)

These are starting heuristics, not VPA's algorithm and not guaranteed safe. The
tool recommends values; it does not patch Kubernetes resources. All margins,
throttling thresholds, and resource floors live in `engine/config.py`.

## Four separate values

- CPU request starts from P95 CPU usage plus the configured CPU request margin.
- If CPU throttling is above the configured trigger, the CPU request is raised
  to at least peak CPU plus the configured throttling headroom.
- CPU limit starts from observed peak CPU plus the separate CPU limit margin,
  and is never lower than the CPU request.
- Memory request is the larger of P95 memory plus its request margin and the
  observed peak, then applies the configured minimum floor.
- Memory limit starts from observed peak memory plus the separate memory limit
  margin, and is never lower than the memory request.
- If the observation window reports an OOMKilled last termination, the optimizer
  defers both memory recommendations. Investigate the event and gather new data
  before considering a memory decrease.

All calculations round up to whole millicores or MiB. The limit margins and
throttling trigger are configurable starting assumptions; validate them over
longer tests before using recommendations in a real deployment.

## Validation notes

- The optimizer consumes the analyzer's P95 and peak values. Reject summaries
  marked `no_data` or `insufficient_data` before calling it.
- The OOM signal is the last termination reason, not an event counter.
- SLO validation remains a separate step. Failed latency or error checks must
  block acceptance of a candidate; the optimizer does not apply it.
- `results/phase8-smoke-summary.json` contains measurements from one run and a
  separately labeled recommendation preview. The preview is not measured data.
