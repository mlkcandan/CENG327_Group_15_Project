"""Cross-validation and evaluation using existing held-out data, without writes
to other members' source files, scenarios or generated result files.
"""

import csv
import io
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from numpy.testing import assert_allclose

from src import evaluator
from src.data_generator import load_parameters
from src.nominal_model import export_results, solve_nominal
from src.robust_model import nominal_cost, solve_gamma_sweep, solve_robust, verify_solution


ROOT = Path(__file__).resolve().parents[1]
TOL = 1e-7


def read_held_out(params):
    """Read Member 4's persisted scenarios in the shared month order."""
    with evaluator.SCENARIOS_FILE.open(newline="") as file:
        rows = list(csv.DictReader(file))
    scenarios = {}
    for row in rows:
        scenario = scenarios.setdefault(int(row["scenario_id"]), {})
        month = int(row["month"])
        if month in scenario:
            raise ValueError("Duplicate scenario/month pair.")
        scenario[month] = float(row["realized_demand"])
    months = params["month"].tolist()
    if any(set(scenario) != set(months) for scenario in scenarios.values()):
        raise ValueError("Scenario horizon does not match shared parameters.")
    return np.array([[scenarios[sid][month] for month in months] for sid in sorted(scenarios)])


def assert_summary_rows_match(test_case, computed, saved, cost_errors):
    """Compare either saved format by model key, validating keys before indexing."""
    robust_keys = {("robust", str(gamma)) for gamma in range(13)}
    nominal_key = ("nominal", "")

    def index_rows(rows, expected_keys, label):
        indexed = {}
        for row in rows:
            key = (row["model_type"], str(row["gamma"]))
            test_case.assertNotIn(key, indexed, msg=f"Duplicate {label} model key: {key}")
            indexed[key] = row
        test_case.assertEqual(set(indexed), expected_keys,
                              msg=f"Missing or unexpected {label} model keys")
        return indexed

    actual_by_key = index_rows(computed, robust_keys | {nominal_key}, "computed")
    saved_keys = robust_keys.copy()
    if any(row["model_type"] == "nominal" for row in saved):
        saved_keys.add(nominal_key)
    saved_by_key = index_rows(saved, saved_keys, "saved")
    for model_key, recorded in saved_by_key.items():
        actual = actual_by_key[model_key]
        test_case.assertEqual(actual.keys(), recorded.keys(), msg=str(model_key))
        for metric in actual.keys() - {"gamma", "model_type"}:
            test_case.assertAlmostEqual(float(actual[metric]), float(recorded[metric]),
                                        delta=cost_errors.get(metric, 2e-5),
                                        msg=f"{model_key}: {metric}")


class NominalIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.params = load_parameters()
        # Finish both optimizations before reading any held-out demands.
        cls.nominal = solve_nominal(cls.params)
        cls.robust_zero = solve_robust(cls.params, 0)
        cls.demand = read_held_out(cls.params)

    def assert_nominal_feasible(self, p, s):
        self.assertTrue(s["success"], s["message"])
        inventory = p["initial_inventory"] + np.cumsum(s["x"] + s["y"] - p["nominal_demand"])
        assert_allclose(s["inv_nominal"], inventory, atol=TOL, rtol=0)
        for values, capacity in ((s["x"], p["reg_capacity"]), (s["y"], p["ot_capacity"]),
                                 (inventory, p["storage_capacity"])):
            self.assertTrue(np.all(values >= -TOL))
            self.assertTrue(np.all(values <= capacity + TOL))
        return nominal_cost(p, s["x"], s["y"])

    def test_gamma_zero_equivalence_on_shared_dataset(self):
        p, nominal, robust = self.params, self.nominal, self.robust_zero
        for solution in (nominal, robust):
            recomputed = self.assert_nominal_feasible(p, solution)
            self.assertAlmostEqual(recomputed, solution["nominal_cost"], delta=TOL)
        self.assertAlmostEqual(nominal["nominal_cost"], robust["worst_case_cost"], delta=TOL)
        self.assertAlmostEqual(robust["nominal_cost"], robust["worst_case_cost"], delta=TOL)
        wc_cost, min_stock, excess = verify_solution(p, robust)
        self.assertAlmostEqual(wc_cost, nominal["nominal_cost"], delta=TOL)
        self.assertGreaterEqual(min_stock, -TOL)
        self.assertLessEqual(excess, TOL)

    def test_gamma_zero_equivalence_on_varied_small_instances(self):
        for demand, initial in (([2.5], 0), ([0.0], 1), ([3, 8], 1), ([2, 3, 1], 0)):
            with self.subTest(demand=demand, initial=initial):
                n = len(demand)
                p = {key: value[:n].copy() if isinstance(value, np.ndarray) else value
                     for key, value in self.params.items()}
                p.update(horizon=n, nominal_demand=np.array(demand), initial_inventory=initial)
                p["reg_cost"] = np.linspace(2, 4, n)
                p["ot_cost"] = np.linspace(5, 6, n)
                p["holding_cost"] = np.linspace(0.1, 0.8, n)
                p["reg_capacity"][:] = 5
                p["ot_capacity"][:] = 4
                p["storage_capacity"][:] = 2
                a, b = solve_nominal(p), solve_robust(p, 0)
                self.assert_nominal_feasible(p, a)
                self.assert_nominal_feasible(p, b)
                self.assertAlmostEqual(a["nominal_cost"], b["worst_case_cost"], delta=TOL)
        p["nominal_demand"][0] = 100
        self.assertFalse(solve_nominal(p)["success"])
        self.assertFalse(solve_robust(p, 0)["success"])

    def test_export_roundtrip_and_nominal_demand_evaluation(self):
        with tempfile.TemporaryDirectory() as tmp:
            export_results(self.params, self.nominal, tmp)
            with patch.object(evaluator, "NOMINAL_PLAN_FILE", Path(tmp) / "nominal_plan.csv"):
                plan = evaluator.load_nominal_plan(self.params)
            rows, summary = evaluator.evaluate_plan(
                self.params, plan, self.params["nominal_demand"][None, :], "nominal")
        self.assertEqual(summary["model_type"], "nominal")
        self.assertEqual(summary["gamma"], "")
        self.assertEqual(rows[0]["shortage_lots"], 0)
        self.assertEqual(rows[0]["storage_violation_months"], 0)
        self.assertAlmostEqual(summary["mean_total_cost"], self.nominal["nominal_cost"], delta=1e-6)

    def test_held_out_evaluation_matches_independent_lost_sales_calculation(self):
        p, s = self.params, self.nominal
        self.assertEqual(self.demand.shape, (1000, p["horizon"]))
        plan = {"x_regular": s["x"], "y_overtime": s["y"]}
        rows, summary = evaluator.evaluate_plan(p, plan, self.demand, "nominal")
        production_cost = np.dot(p["reg_cost"], s["x"]) + np.dot(p["ot_cost"], s["y"])
        for demand, result in zip(self.demand, rows):
            stock, shortage, cost = p["initial_inventory"], 0.0, production_cost
            for t in range(p["horizon"]):
                available = stock + s["x"][t] + s["y"][t]
                missing = max(demand[t] - available, 0)
                stock = max(available - demand[t], 0)
                shortage += missing
                cost += p["holding_cost"][t] * stock + p["shortage_penalty"][t] * missing
            self.assertAlmostEqual(result["shortage_lots"], shortage, delta=1e-6)
            self.assertAlmostEqual(result["total_cost"], cost, delta=1e-6)
        self.assertGreater(summary["mean_shortage_lots"], 0)
        self.assertEqual(summary["storage_violation_scenario_rate_pct"], 0)

    def test_all_plans_evaluation_preserves_existing_artifacts(self):
        protected = [ROOT / "data/test_scenarios.csv", *sorted((ROOT / "results").glob("*.csv"))]
        before = {path: path.read_bytes() for path in protected}
        robust = evaluator.load_robust_plans(self.params)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            export_results(self.params, self.nominal, tmp)
            with patch.object(evaluator, "NOMINAL_PLAN_FILE", tmp / "nominal_plan.csv"):
                nominal = evaluator.load_nominal_plan(self.params)
            results, summaries = evaluator.evaluate_all_plans(self.params, robust, self.demand, nominal)
            evaluator.write_csv(tmp / "evaluation_results.csv", results)
            evaluator.write_csv(tmp / "evaluation_summary.csv", summaries)
            with redirect_stdout(io.StringIO()) as output:
                evaluator.print_summary(summaries)
            self.assertIn("nominal", output.getvalue())
            self.assertEqual(len(results), 14000)
            self.assertEqual(len(summaries), 14)
            self.assertEqual(summaries[0]["model_type"], "nominal")
            self.assertEqual(summaries[0]["gamma"], "")
            # The recorded evaluation used unrounded in-memory demand; only the
            # persisted scenario input was rounded to six decimals. If each
            # demand changes by at most eps, lost-sales stock changes by at most
            # t*eps in period t (max(.,0) is 1-Lipschitz). Period shortage has
            # the same bound. These give cost-specific, justified error budgets.
            eps = 0.5e-6
            stock_error = eps * np.arange(1, self.params["horizon"] + 1)
            holding_error = float(np.dot(self.params["holding_cost"], stock_error))
            shortage_error = float(np.dot(self.params["shortage_penalty"], stock_error))
            # Each compared summary is itself rounded to six decimals.
            output_error = 1e-6 + 1e-9
            cost_errors = {
                "mean_holding_cost": holding_error + output_error,
                "mean_shortage_cost": shortage_error + output_error,
                "mean_production_cost": output_error,
                "mean_total_cost": holding_error + shortage_error + output_error,
                "worst_case_test_cost": holding_error + shortage_error + output_error,
            }
            _, original = evaluator.read_csv(ROOT / "results/evaluation_summary.csv")
            assert_summary_rows_match(self, summaries, original, cost_errors)
        self.assertEqual(before, {path: path.read_bytes() for path in protected})

    def test_recorded_robust_plan_feasibility_and_objective_sweep(self):
        p = self.params
        recorded = evaluator.load_robust_plans(p)
        _, summaries = evaluator.read_csv(ROOT / "results/robust_summary.csv")
        for fresh, saved in zip(solve_gamma_sweep(p), summaries):
            gamma = fresh["gamma"]
            plan = recorded[gamma]
            cost = nominal_cost(p, plan["x_regular"], plan["y_overtime"])
            self.assertAlmostEqual(cost, float(saved["nominal_cost"]), delta=1e-5)
            self.assertAlmostEqual(fresh["worst_case_cost"], float(saved["worst_case_cost"]), delta=1e-5)
            inventory = p["initial_inventory"] + np.cumsum(
                plan["x_regular"] + plan["y_overtime"] - p["nominal_demand"])
            protection = np.array([np.sort(p["demand_dev"][:t+1])[::-1][:gamma].sum()
                                   for t in range(p["horizon"])])
            self.assertTrue(np.all(inventory - protection >= -TOL))
            self.assertTrue(np.all(inventory + protection <= p["storage_capacity"] + TOL))
            h_weights = np.cumsum(p["holding_cost"][::-1])[::-1]
            cost_protection = np.sort(h_weights * p["demand_dev"])[::-1][:gamma].sum()
            self.assertAlmostEqual(cost + cost_protection, float(saved["worst_case_cost"]), delta=1e-5)


class EvaluationSummaryComparisonTests(unittest.TestCase):
    def setUp(self):
        self.computed = [
            {"model_type": "nominal", "gamma": "", "mean_total_cost": 900.0},
            *({"model_type": "robust", "gamma": gamma, "mean_total_cost": 1000.0 + gamma}
              for gamma in range(13)),
        ]
        # CSV values are strings; reverse the order to catch positional comparisons.
        self.saved = [{key: str(value) for key, value in row.items()}
                      for row in reversed(self.computed)]

    def test_summary_comparison_accepts_both_saved_formats(self):
        for include_nominal in (False, True):
            with self.subTest(include_nominal=include_nominal):
                saved = [row for row in self.saved
                         if include_nominal or row["model_type"] == "robust"]
                assert_summary_rows_match(self, self.computed, saved, {})

    def test_summary_comparison_rejects_invalid_model_keys(self):
        for source in ("computed", "saved"):
            rows = getattr(self, source)
            nominal = next(row for row in rows if row["model_type"] == "nominal")
            robust = next(row for row in rows if str(row["gamma"]) == "0")
            invalid_rows = {
                "duplicate robust": [*rows, dict(robust)],
                "duplicate nominal": [*rows, dict(nominal)],
                "missing robust": [row for row in rows if row is not robust],
                "duplicate replacing robust": [row if row is not robust else dict(nominal)
                                               for row in rows],
                "unexpected model": [dict(row, model_type="other") if row is robust else row
                                     for row in rows],
                "unexpected gamma": [dict(row, gamma=13) if row is robust else row
                                     for row in rows],
                "nominal with gamma": [dict(row, gamma=0) if row is nominal else row
                                       for row in rows],
            }
            if source == "computed":
                invalid_rows["missing nominal"] = [row for row in rows if row is not nominal]
            for defect, invalid in invalid_rows.items():
                with self.subTest(source=source, defect=defect):
                    computed = invalid if source == "computed" else self.computed
                    saved = invalid if source == "saved" else self.saved
                    with self.assertRaisesRegex(AssertionError, "model key"):
                        assert_summary_rows_match(self, computed, saved, {})

    def test_summary_comparison_checks_nominal_and_robust_metrics(self):
        for index, row in enumerate(self.saved):
            with self.subTest(model_type=row["model_type"], gamma=row["gamma"]):
                saved = [dict(recorded) for recorded in self.saved]
                saved[index]["mean_total_cost"] = float(row["mean_total_cost"]) + 1
                with self.assertRaisesRegex(AssertionError, "mean_total_cost"):
                    assert_summary_rows_match(self, self.computed, saved, {})


if __name__ == "__main__":
    unittest.main()
