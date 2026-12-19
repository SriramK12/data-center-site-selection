import unittest
from itertools import permutations
import numpy as np
from site_selection.model import demo_sites, rank_sites, haversine, cost_scenarios, optimize_route, tour_cost, analyze


class SiteTests(unittest.TestCase):
    def test_dominance_constant_features_and_weight_scale(self):
        frame = demo_sites(count=6)
        frame["electricity_cents_kwh"] = np.arange(1, 7)
        frame["fiber_distance_km"] = 5
        frame["cooling_degree_days"] = 100
        result = rank_sites(frame)
        self.assertEqual(result.site_id.tolist(), frame.site_id.tolist())
        self.assertTrue(np.isfinite(result.score).all())
        np.testing.assert_allclose(result.score, rank_sites(frame, (5, 3, 2)).score)

    def test_haversine_known_distance(self):
        distance = haversine([[0, 0], [0, 1]])
        self.assertAlmostEqual(distance[0, 1], 111.195, places=2)
        np.testing.assert_allclose(distance, distance.T)

    def test_exact_solver_against_independent_bruteforce(self):
        sites = rank_sites(demo_sites(count=6)).head(4)
        matrix = np.array([[0, 9, 4, 7, 8], [5, 0, 3, 6, 4], [4, 3, 0, 2, 5],
                           [7, 6, 2, 0, 3], [8, 4, 5, 3, 0]], dtype=float)
        route, cost = optimize_route(sites, matrix, visits=3, score_tolerance=1)
        all_costs = [tour_cost(p, matrix) for p in permutations(range(1, 5), 3)]
        self.assertEqual(cost, min(all_costs))
        self.assertEqual(len(set(route)), 3)

    def test_quality_constraint_and_scenario_reproducibility(self):
        top = rank_sites(demo_sites()).head(10)
        scenarios = cost_scenarios(top, 10)
        np.testing.assert_array_equal(scenarios, cost_scenarios(top, 10))
        route, _ = optimize_route(top, scenarios.mean(axis=0), score_tolerance=0)
        self.assertEqual(set(route), set(range(1, 7)))
        self.assertTrue((scenarios[:, np.arange(11), np.arange(11)] == 0).all())

    def test_invalid_data_and_same_site_baseline(self):
        frame = demo_sites(count=8)
        _, _, report = analyze(frame, simulations=20)
        self.assertEqual(set(report["optimized_route"][1:-1]), set(report["baseline_same_sites_score_order"]))
        frame.loc[0, "latitude"] = np.nan
        with self.assertRaises(ValueError):
            rank_sites(frame)


if __name__ == "__main__":
    unittest.main()
