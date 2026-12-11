"""CSV precision, reproducibility and command-line behavior checks."""

import csv
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from numpy.testing import assert_allclose

from src.data_generator import PARAMETER_COLUMNS, load_parameters
from src.nominal_model import export_results, solve_nominal


ROOT = Path(__file__).resolve().parents[1]


class NominalExportTests(unittest.TestCase):
    def test_export_costs_quantities_and_precision(self):
        p = load_parameters()
        # Fractional perturbation checks serialization beyond four decimals.
        p["initial_inventory"] += 0.0000123456
        s = solve_nominal(p)
        self.assertTrue(s["success"], s["message"])
        with tempfile.TemporaryDirectory() as tmp:
            rows, summary = export_results(p, s, tmp)
            with (Path(tmp) / "nominal_plan.csv").open() as file:
                written = list(csv.DictReader(file))
            with (Path(tmp) / "nominal_summary.csv").open() as file:
                saved_summary = list(csv.DictReader(file))
            self.assertEqual(len(written), p["horizon"])
            self.assertEqual(len(saved_summary), 1)
            for key, expected in (("x_regular", s["x"]), ("y_overtime", s["y"]),
                                  ("inv_nominal", s["inv_nominal"]),
                                  ("total_production", s["production"])):
                assert_allclose([float(r[key]) for r in written], expected, atol=1e-12, rtol=0)
            for t, row in enumerate(rows):
                self.assertAlmostEqual(row["regular_cost"], p["reg_cost"][t] * s["x"][t])
                self.assertAlmostEqual(row["overtime_cost"], p["ot_cost"][t] * s["y"][t])
                self.assertAlmostEqual(row["holding_cost"], p["holding_cost"][t] * s["inv_nominal"][t])
                self.assertAlmostEqual(row["total_monthly_cost"], sum(row[k] for k in
                                       ("regular_cost", "overtime_cost", "holding_cost")))
            self.assertAlmostEqual(sum(r["total_monthly_cost"] for r in rows), s["nominal_cost"])
            for key, expected in (("nominal_cost", s["nominal_cost"]),
                                  ("total_regular", s["x"].sum()),
                                  ("total_overtime", s["y"].sum()),
                                  ("total_production", s["production"].sum()),
                                  ("average_inventory", s["inv_nominal"].mean()),
                                  ("maximum_inventory", s["inv_nominal"].max()),
                                  ("final_inventory", s["inv_nominal"][-1])):
                self.assertAlmostEqual(float(saved_summary[0][key]), expected)
            self.assertAlmostEqual(summary["nominal_shortage"], 0, delta=1e-7)
            first = {path.name: path.read_bytes() for path in Path(tmp).iterdir()}
            export_results(p, solve_nominal(p), tmp)
            self.assertEqual(first, {path.name: path.read_bytes() for path in Path(tmp).iterdir()})

    def test_failed_solve_does_not_create_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "not_created"
            with self.assertRaisesRegex(ValueError, "unsuccessful"):
                export_results(load_parameters(), {"success": False, "message": "Infeasible"}, target)
            self.assertFalse(target.exists())

    def test_direct_and_module_execution_from_other_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            direct = subprocess.run([sys.executable, str(ROOT / "src/nominal_model.py"),
                                     "--out-dir", tmp], cwd=tmp, capture_output=True, text=True)
            self.assertEqual(direct.returncode, 0, direct.stderr)
            first = (Path(tmp) / "nominal_plan.csv").read_bytes()
            module = subprocess.run([sys.executable, "-m", "src.nominal_model", "--out-dir", tmp],
                                    cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(module.returncode, 0, module.stderr)
            self.assertIn("Optimal nominal cost", module.stdout)
            self.assertEqual(first, (Path(tmp) / "nominal_plan.csv").read_bytes())

    def test_cli_input_errors_and_infeasibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            params_file = tmp / "params.csv"
            for demand, expected_code in ((-1, 2), (1000, 1)):
                with self.subTest(demand=demand):
                    with params_file.open("w", newline="") as file:
                        writer = csv.DictWriter(file, fieldnames=PARAMETER_COLUMNS)
                        writer.writeheader()
                        writer.writerow({key: demand if key == "nominal_demand" else 1
                                         for key in PARAMETER_COLUMNS})
                    completed = subprocess.run(
                        [sys.executable, "-m", "src.nominal_model", "--params", str(params_file),
                         "--out-dir", str(tmp / "outputs")],
                        cwd=ROOT, capture_output=True, text=True)
                    self.assertEqual(completed.returncode, expected_code, completed.stderr)
                    self.assertFalse((tmp / "outputs").exists())


if __name__ == "__main__":
    unittest.main()
