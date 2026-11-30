import unittest

from engine.analyzer import analyze_collected_metrics, summarize
from engine.config import EngineConfig


class TestCollectedMetricAnalysis(unittest.TestCase):
    def test_converts_cpu_to_millicores_and_drops_nan(self):
        result = analyze_collected_metrics(
            {
                "cpu_usage_cores": [
                    {
                        "metric": {"pod": "app-1"},
                        "values": [[1, "0.1"], [2, "0.2"], [3, "NaN"]],
                    }
                ]
            },
            EngineConfig(min_samples=2),
        )

        summary = result["cpu_usage_cores"]["by_group"]["app-1"]
        self.assertEqual(summary["count"], 2)
        self.assertEqual(summary["mean"], 150)
        self.assertEqual(summary["P95"], 195)
        self.assertFalse(summary["insufficient_data"])

    def test_converts_memory_bytes_to_mib(self):
        result = analyze_collected_metrics(
            {
                "memory_working_set_bytes": [
                    {
                        "metric": {"pod": "app-1"},
                        "values": [[1, str(2 * 1024 * 1024)]],
                    }
                ]
            },
            EngineConfig(min_samples=1),
        )

        self.assertEqual(
            result["memory_working_set_bytes"]["by_group"]["app-1"]["P95"], 2
        )

    def test_latency_summaries_keep_pod_and_route_separate(self):
        metrics = {
            "latency_percentile_ms": [
                {
                    "metric": {"pod": "app-1", "route": "/fast"},
                    "values": [[1, "10"], [2, "20"]],
                },
                {
                    "metric": {"pod": "app-1", "route": "/work"},
                    "values": [[1, "100"], [2, "200"]],
                },
            ]
        }

        result = analyze_collected_metrics(metrics, EngineConfig(min_samples=1))

        groups = result["latency_percentile_ms"]["by_group"]
        self.assertEqual(set(groups), {"app-1|/fast", "app-1|/work"})
        self.assertEqual(groups["app-1|/fast"]["P95"], 19.5)
        self.assertEqual(groups["app-1|/work"]["P95"], 195)

    def test_oom_status_is_reported_as_a_flag_not_event_count(self):
        result = analyze_collected_metrics(
            {
                "last_termination_oom_killed": [
                    {
                        "metric": {"pod": "app-1"},
                        "values": [[1, "0"], [2, "1"], [3, "1"]],
                    }
                ]
            }
        )

        summary = result["last_termination_oom_killed"]["by_group"]["app-1"]
        self.assertTrue(summary["oom_observed"])
        self.assertEqual(summary["positive_samples"], 2)

    def test_missing_series_is_explicit_no_data(self):
        result = analyze_collected_metrics({"cpu_usage_cores": []})
        self.assertTrue(result["cpu_usage_cores"]["no_data"])

    def test_non_finite_samples_are_reported_as_no_data(self):
        result = analyze_collected_metrics(
            {
                "latency_percentile_ms": [
                    {
                        "metric": {"pod": "app-1", "route": "/fast"},
                        "values": [[1, "NaN"], [2, "+Inf"]],
                    }
                ]
            }
        )
        self.assertTrue(result["latency_percentile_ms"]["no_data"])

    def test_summary_drops_infinite_values(self):
        result = summarize([1, float("inf"), float("-inf")], min_samples=1)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["dropped"], 2)


if __name__ == "__main__":
    unittest.main()
