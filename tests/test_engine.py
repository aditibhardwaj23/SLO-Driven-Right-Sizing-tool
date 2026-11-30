import unittest

from engine.analyzer import percentile, summarize
from engine.config import EngineConfig
from engine.optimizer import (
    recommend_cpu_limit_m,
    recommend_cpu_request_m,
    recommend_memory_limit_mi,
    recommend_memory_request_mi,
    recommend_resources,
)
from engine.slo_validator import evaluate


class TestAnalyzer(unittest.TestCase):
    def test_percentile_median(self):
        self.assertEqual(percentile([1, 2, 3, 4, 5], 50), 3)

    def test_percentile_single_value(self):
        self.assertEqual(percentile([7], 95), 7)

    def test_summarize_peak(self):
        self.assertEqual(summarize([100, 200, 300])["peak"], 300)


class TestOptimizer(unittest.TestCase):
    def test_cpu_example_from_design(self):
        # P95 600m with 20% margin -> 720m (illustrative example from the design notes)
        self.assertEqual(recommend_cpu_request_m(600), 720)

    def test_memory_example_from_design(self):
        # P95 800Mi with 25% margin -> 1000Mi
        self.assertEqual(recommend_memory_request_mi(800), 1000)

    def test_minimum_floor(self):
        self.assertEqual(recommend_cpu_request_m(1, EngineConfig()), 50)

    def test_four_recommendations_use_distinct_request_and_limit_formulas(self):
        result = recommend_resources(
            p95_cpu_m=209.76,
            peak_cpu_m=228.30,
            p95_memory_mi=72.74,
            peak_memory_mi=72.74,
            cpu_throttling_pct=0,
            oom_observed=False,
        )

        self.assertEqual(result["cpu_request_m"], 252)
        self.assertEqual(result["cpu_limit_m"], 343)
        self.assertEqual(result["memory_request_mi"], 91)
        self.assertEqual(result["memory_limit_mi"], 110)
        self.assertGreater(result["cpu_limit_m"], result["cpu_request_m"])
        self.assertGreater(result["memory_limit_mi"], result["memory_request_mi"])

    def test_throttling_adds_configured_headroom(self):
        result = recommend_resources(
            p95_cpu_m=100,
            peak_cpu_m=200,
            p95_memory_mi=100,
            peak_memory_mi=100,
            cpu_throttling_pct=6,
        )

        self.assertTrue(result["safety_flags"]["cpu_throttling_threshold_exceeded"])
        self.assertEqual(result["cpu_request_m"], 250)
        self.assertEqual(result["cpu_limit_m"], 300)

    def test_oom_defers_both_memory_recommendations(self):
        result = recommend_resources(100, 150, 100, 120, oom_observed=True)

        self.assertIsNone(result["memory_request_mi"])
        self.assertIsNone(result["memory_limit_mi"])
        self.assertTrue(result["safety_flags"]["memory_recommendation_deferred_for_oom"])

    def test_limit_helpers_never_return_less_than_request_or_floor(self):
        self.assertEqual(recommend_cpu_limit_m(1, cpu_request_m=75), 75)
        self.assertEqual(recommend_memory_limit_mi(1, memory_request_mi=100), 100)

    def test_memory_helpers_defer_after_oom(self):
        self.assertIsNone(recommend_memory_request_mi(100, oom_observed=True))
        self.assertIsNone(recommend_memory_limit_mi(100, oom_observed=True))

    def test_negative_measurement_is_rejected(self):
        with self.assertRaises(ValueError):
            recommend_cpu_request_m(-1)


class TestSLOValidator(unittest.TestCase):
    def test_passes(self):
        self.assertTrue(evaluate(170, 0.3, 99.95).passed)

    def test_fails_latency_and_errors(self):
        result = evaluate(350, 1.5, 99.95)
        self.assertFalse(result.passed)
        self.assertEqual(set(result.failed_checks()), {"p95_latency_ms", "error_rate_pct"})


if __name__ == "__main__":
    unittest.main()
