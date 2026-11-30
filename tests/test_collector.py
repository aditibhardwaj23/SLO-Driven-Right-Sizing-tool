import unittest
from unittest.mock import Mock, patch

from engine.collector import build_metric_queries, collect_metrics, query, query_range
from engine.config import EngineConfig


class TestMetricQueryBuilder(unittest.TestCase):
    def test_builds_all_supported_signals_with_configured_scope(self):
        config = EngineConfig(
            namespace="shop",
            container_name="store",
            percentile=90,
            prometheus_rate_window="2m",
        )

        queries = build_metric_queries(config)

        self.assertEqual(
            set(queries),
            {
                "cpu_usage_cores",
                "memory_working_set_bytes",
                "cpu_throttled_periods_pct",
                "latency_percentile_ms",
                "http_5xx_error_rate_pct",
                "last_termination_oom_killed",
            },
        )
        self.assertIn('namespace="shop",container="store"', queries["cpu_usage_cores"])
        self.assertIn("[2m]", queries["cpu_usage_cores"])
        self.assertIn("histogram_quantile(0.9", queries["latency_percentile_ms"])
        self.assertIn(" by (namespace, pod, route, le)", queries["latency_percentile_ms"])
        self.assertIn('status=~"5.."', queries["http_5xx_error_rate_pct"])
        self.assertIn("or (0 *", queries["http_5xx_error_rate_pct"])
        self.assertIn('reason="OOMKilled"', queries["last_termination_oom_killed"])
        self.assertIn("kube_pod_container_info", queries["last_termination_oom_killed"])

    def test_escapes_label_values(self):
        queries = build_metric_queries(EngineConfig(namespace='team"blue'))
        self.assertIn('namespace="team\\"blue"', queries["memory_working_set_bytes"])


class TestPrometheusHttpHelpers(unittest.TestCase):
    @patch("engine.collector.requests.get")
    def test_instant_query_returns_result_series(self, get):
        get.return_value.json.return_value = {
            "status": "success",
            "data": {"result": [{"metric": {"pod": "sample-app-1"}, "value": [1, "0.5"]}]},
        }

        result = query(EngineConfig(prometheus_url="http://prometheus/"), "up")

        self.assertEqual(result[0]["metric"]["pod"], "sample-app-1")
        get.assert_called_once_with(
            "http://prometheus/api/v1/query", params={"query": "up"}, timeout=10
        )

    @patch("engine.collector.requests.get")
    def test_range_query_uses_configured_step_by_default(self, get):
        get.return_value.json.return_value = {"status": "success", "data": {"result": []}}

        query_range(EngineConfig(prometheus_step="1m"), "up", 10, 20)

        self.assertEqual(get.call_args.kwargs["params"]["step"], "1m")
        self.assertEqual(get.call_args.kwargs["params"]["start"], 10)
        self.assertEqual(get.call_args.kwargs["params"]["end"], 20)

    @patch("engine.collector.requests.get")
    def test_prometheus_api_error_is_reported(self, get):
        response = Mock()
        response.json.return_value = {
            "status": "error",
            "error": "bad_data",
            "errorType": "bad_data",
        }
        get.return_value = response

        with self.assertRaisesRegex(RuntimeError, "bad_data"):
            query(EngineConfig(), "invalid_promql")

    @patch("engine.collector.query_range")
    def test_collect_metrics_queries_each_signal(self, range_query):
        range_query.side_effect = lambda config, promql, start, end, step: [
            {"metric": {"query": promql}, "values": []}
        ]

        result = collect_metrics(EngineConfig(), start=1, end=2, step="15s")

        self.assertEqual(len(result), 6)
        self.assertEqual(range_query.call_count, 6)
        self.assertTrue(all(series for series in result.values()))
        self.assertTrue(all(call.args[4] == "15s" for call in range_query.call_args_list))


if __name__ == "__main__":
    unittest.main()
