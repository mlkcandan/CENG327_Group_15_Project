"""Mathematical checks for Member 2's deterministic production planning LP."""

import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal

from src.data_generator import load_parameters
from src.nominal_model import solve_nominal


TOL = 1e-7


def small_parameters(demand=(3.0, 8.0), initial=1.0):
    """Two-month instance: prebuild 2 lots, then use 1 lot of overtime."""
    horizon = len(demand)
    return {
        "horizon": horizon, "month": np.arange(1, horizon + 1),
        "nominal_demand": np.array(demand, dtype=float),
        "reg_cost": np.full(horizon, 2.0), "ot_cost": np.full(horizon, 5.0),
        "holding_cost": np.full(horizon, 0.5),
        "reg_capacity": np.full(horizon, 5.0), "ot_capacity": np.full(horizon, 4.0),
        "storage_capacity": np.full(horizon, 2.0), "initial_inventory": initial,
    }


class NominalModelTests(unittest.TestCase):
    def assert_feasible(self, p, s):
        self.assertTrue(s["success"], s["message"])
        previous = np.r_[p["initial_inventory"], s["inv_nominal"][:-1]]
        assert_allclose(previous + s["x"] + s["y"] - s["inv_nominal"],
                        p["nominal_demand"], atol=TOL, rtol=0)
        assert_allclose(s["production"], s["x"] + s["y"], atol=TOL, rtol=0)
        for key, cap in (("x", "reg_capacity"), ("y", "ot_capacity"),
                         ("inv_nominal", "storage_capacity")):
            self.assertTrue(np.all(np.isfinite(s[key])))
            self.assertTrue(np.all(s[key] >= -TOL))
            self.assertTrue(np.all(s[key] <= np.asarray(p[cap]) + TOL))
        # Reconstruct stock independently from production, not the LP variables.
        inventory = p["initial_inventory"] + np.cumsum(s["production"] - p["nominal_demand"])
        assert_allclose(s["inv_nominal"], inventory, atol=TOL, rtol=0)
        objective = np.dot(p["reg_cost"], s["x"]) + np.dot(p["ot_cost"], s["y"])
        objective += np.dot(p["holding_cost"], inventory)
        self.assertAlmostEqual(s["nominal_cost"], objective, delta=TOL)

    def test_actual_dataset_and_loader_contract(self):
        p = load_parameters()
        s = solve_nominal(p)
        self.assert_feasible(p, s)
        self.assertEqual(s["status"], 0)
        self.assertEqual(s["n_vars"], 3 * p["horizon"])
        self.assertEqual(s["n_cons"], p["horizon"])
        # Independent optimality certificate for this dataset: a feasible dual
        # with the following monthly balance prices (a dataset-specific witness).
        # For min(c*v), A*v=b, 0<=v<=u, the dual bound is
        # lambda*b + sum u_j*min(0, c_j-(A.T*lambda)_j).
        prices = np.array([100, 108, 116, 124, 132, 123, 131, 139, 147, 155, 155, 100])
        stock_reduced = p["holding_cost"] + prices - np.r_[prices[1:], 0.0]
        dual = np.dot(prices, p["nominal_demand"]) - prices[0] * p["initial_inventory"]
        for reduced, capacity in (
            (p["reg_cost"] - prices, p["reg_capacity"]),
            (p["ot_cost"] - prices, p["ot_capacity"]),
            (stock_reduced, p["storage_capacity"]),
        ):
            dual += np.dot(np.minimum(reduced, 0), capacity)
        self.assertAlmostEqual(s["nominal_cost"], dual, delta=TOL)

    def test_analytical_optimum_with_binding_storage(self):
        p = small_parameters()
        s = solve_nominal(p)
        self.assert_feasible(p, s)
        # 10 lots needed after initial stock. Storage permits only 4 regular in
        # month 1; month 2 permits 5. At least 1 overtime lot is necessary.
        # 9*2 + 1*5 + 2*0.5 = 24, achieved by the following plan.
        assert_allclose(s["x"], [4, 5], atol=TOL, rtol=0)
        assert_allclose(s["y"], [0, 1], atol=TOL, rtol=0)
        assert_allclose(s["inv_nominal"], [2, 0], atol=TOL, rtol=0)
        self.assertAlmostEqual(s["nominal_cost"], 24, delta=TOL)

    def test_binding_overtime_and_regular_capacities(self):
        p = small_parameters(demand=(9,), initial=0)
        s = solve_nominal(p)
        self.assert_feasible(p, s)
        assert_allclose(s["x"], [5], atol=TOL, rtol=0)
        assert_allclose(s["y"], [4], atol=TOL, rtol=0)
        self.assertAlmostEqual(s["nominal_cost"], 30, delta=TOL)

    def test_single_period_initial_stock_avoids_production(self):
        p = small_parameters(demand=(3,), initial=4)
        s = solve_nominal(p)
        self.assert_feasible(p, s)
        assert_allclose(s["production"], [0], atol=TOL, rtol=0)
        assert_allclose(s["inv_nominal"], [1], atol=TOL, rtol=0)
        self.assertAlmostEqual(s["nominal_cost"], 0.5, delta=TOL)

    def test_zero_demand_with_and_without_initial_stock(self):
        for initial in (0, 1):
            with self.subTest(initial=initial):
                p = small_parameters(demand=(0, 0), initial=initial)
                s = solve_nominal(p)
                self.assert_feasible(p, s)
                assert_allclose(s["production"], 0, atol=TOL, rtol=0)
                assert_allclose(s["inv_nominal"], initial, atol=TOL, rtol=0)
                self.assertAlmostEqual(s["nominal_cost"], initial, delta=TOL)

    def test_zero_costs_and_capacities_are_valid(self):
        p = small_parameters(demand=(0,), initial=0)
        for key in ("reg_cost", "ot_cost", "holding_cost", "reg_capacity",
                    "ot_capacity", "storage_capacity"):
            p[key][:] = 0
        s = solve_nominal(p)
        self.assert_feasible(p, s)
        self.assertEqual(s["nominal_cost"], 0)

    def test_infeasible_supply(self):
        p = small_parameters(demand=(10,), initial=0)
        s = solve_nominal(p)
        self.assertFalse(s["success"])
        self.assertEqual(s["status"], 2)
        self.assertIn("infeasible", s["message"].lower())
        self.assertNotIn("x", s)
        self.assertNotIn("nominal_cost", s)

    def test_infeasible_storage_without_disposal(self):
        p = small_parameters(demand=(0,), initial=3)
        s = solve_nominal(p)
        self.assertFalse(s["success"])
        self.assertEqual(s["status"], 2)

    def test_monthly_supply_timing_can_be_infeasible(self):
        p = small_parameters(demand=(10, 0), initial=0)
        # Total two-month capacity is ample, but month 1 cannot borrow month 2.
        self.assertEqual(solve_nominal(p)["status"], 2)

    def test_floating_point_quantities(self):
        p = small_parameters(demand=(0.3, 0.7), initial=0.1)
        p["reg_capacity"] = np.array([0.3, 0.5])
        s = solve_nominal(p)
        self.assert_feasible(p, s)
        assert_allclose(s["x"], [0.3, 0.5], atol=1e-9, rtol=0)
        assert_allclose(s["y"], [0, 0.1], atol=1e-9, rtol=0)
        self.assertAlmostEqual(s["nominal_cost"], 2.15, delta=1e-9)

    def test_missing_keys(self):
        for key in small_parameters():
            with self.subTest(key=key):
                p = small_parameters()
                del p[key]
                with self.assertRaises(ValueError):
                    solve_nominal(p)

    def test_malformed_parameters(self):
        cases = [("horizon", v) for v in (0, -1, 2.0, True, "2", None)]
        cases += [("month", v) for v in ([1, 1], [2, 1], [0, 1], [1, 2.5])]
        cases += [("initial_inventory", v) for v in ([-1], [1], -1, np.inf, np.nan, True, "1")]
        for key in ("nominal_demand", "reg_cost", "ot_cost", "holding_cost",
                    "reg_capacity", "ot_capacity", "storage_capacity"):
            cases += [(key, v) for v in (-1, [1], [[1, 2]], [-1, 2], [np.nan, 1],
                                        [np.inf, 1], [1j, 2], ["a", "b"], [True, False])]
        cases += [("demand_dev", [-1, 0]), ("shortage_penalty", [np.nan, 1])]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                p = small_parameters()
                p[key] = value
                with self.assertRaises(ValueError):
                    solve_nominal(p)
        for value in (None, [], 42):
            with self.subTest(params=value), self.assertRaises(ValueError):
                solve_nominal(value)

    def test_solver_failure_is_reported_without_plan(self):
        failed = SimpleNamespace(success=False, status=4, message="Numerical failure")
        with patch("src.nominal_model.linprog", return_value=failed):
            s = solve_nominal(small_parameters())
        self.assertFalse(s["success"])
        self.assertEqual(s["status"], 4)
        self.assertEqual(s["message"], "Numerical failure")
        self.assertNotIn("production", s)

    def test_inputs_are_not_mutated(self):
        p = load_parameters()
        original = copy.deepcopy(p)
        solve_nominal(p)
        for key in p:
            assert_array_equal(p[key], original[key])

    def test_uncertainty_and_shortage_penalty_do_not_change_nominal_model(self):
        p = load_parameters()
        baseline = solve_nominal(p)
        p["demand_dev"] *= 10
        p["shortage_penalty"] *= 10
        s = solve_nominal(p)
        self.assertAlmostEqual(s["nominal_cost"], baseline["nominal_cost"], delta=TOL)
        self.assert_feasible(p, s)


if __name__ == "__main__":
    unittest.main()
