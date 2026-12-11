"""Member 2: deterministic production and inventory planning with HiGHS.

Uses the shared loader's parameter dictionary and the result naming convention
of ``robust_model.solve_robust``. Quantities are continuous lots (100 garments).
Shortage is forbidden here; lost sales and their penalties belong to evaluation.
"""

from __future__ import annotations

import argparse
import csv
from collections.abc import Mapping
from numbers import Integral
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import linprog

if __package__:
    from .data_generator import DEFAULT_PARAMS_PATH, load_parameters
else:
    from data_generator import DEFAULT_PARAMS_PATH, load_parameters


RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"


def _validate_parameters(params: Mapping[str, Any]) -> dict[str, Any]:
    """Copy and validate the shared arrays without modifying the caller's data.

    Costs, capacities, demand and initial stock must be finite and nonnegative.
    Optional evaluation/uncertainty arrays are checked when supplied, but never
    enter the nominal LP. Storage limits apply to period-end inventory only;
    initial stock may exceed the first limit if demand consumes the excess.
    """
    if not isinstance(params, Mapping):
        raise ValueError("params must be a mapping from shared parameter names to values.")
    horizon = params.get("horizon")
    if isinstance(horizon, (bool, np.bool_)) or not isinstance(horizon, Integral) or horizon < 1:
        raise ValueError("horizon must be a positive integer.")

    validated: dict[str, Any] = {"horizon": int(horizon)}
    fields = (
        "month", "nominal_demand", "reg_cost", "ot_cost", "holding_cost",
        "reg_capacity", "ot_capacity", "storage_capacity", "initial_inventory",
    )
    optional = tuple(key for key in ("demand_dev", "shortage_penalty") if key in params)
    for key in fields + optional:
        if key not in params:
            raise ValueError(f"Missing required parameter: {key}.")
        try:
            raw = np.asarray(params[key])
            if raw.dtype.kind not in "iuf":
                raise ValueError("Expected real numeric values.")
            values = np.array(raw, dtype=float, copy=True)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError(f"{key} must contain real numeric values.") from error
        expected_shape = () if key == "initial_inventory" else (horizon,)
        if values.shape != expected_shape:
            raise ValueError(f"{key} must have shape {expected_shape}; got {values.shape}.")
        if not np.all(np.isfinite(values)) or np.any(values < 0):
            raise ValueError(f"{key} must contain finite, nonnegative values.")
        if key == "month":
            if np.any(values < 1) or np.any(values != np.floor(values)) or np.any(np.diff(values) <= 0):
                raise ValueError("month must contain strictly increasing positive integer labels.")
        validated[key] = float(values) if key == "initial_inventory" else values
    return validated


def solve_nominal(params: Mapping[str, Any]) -> dict[str, Any]:
    """Minimize production and period-end holding cost at nominal demand.

    The variables are ``[x_1..x_T, y_1..y_T, I_1..I_T]``. Balance is
    ``I_(t-1) + x_t + y_t - I_t = d_t``, with the given initial stock.
    All variables have nonnegative lower bounds and their respective capacity
    upper bounds. There is no imposed terminal stock, disposal or shortage.

    Invalid inputs raise ValueError. A solver failure (including infeasibility)
    returns success=False, the HiGHS message and SciPy status, without a plan or
    objective. On success, x, y, production, inv_nominal and nominal_cost match
    the robust module's public result keys. Inputs are never modified.
    """
    p = _validate_parameters(params)
    horizon = p["horizon"]
    identity = np.eye(horizon)
    inventory_balance = -identity + np.eye(horizon, k=-1)
    a_eq = np.hstack((identity, identity, inventory_balance))
    b_eq = p["nominal_demand"].copy()
    b_eq[0] -= p["initial_inventory"]
    costs = np.concatenate((p["reg_cost"], p["ot_cost"], p["holding_cost"]))
    upper = np.concatenate((p["reg_capacity"], p["ot_capacity"], p["storage_capacity"]))
    result = linprog(costs, A_eq=a_eq, b_eq=b_eq,
                     bounds=[(0.0, float(limit)) for limit in upper], method="highs")

    solution = {
        "success": bool(result.success), "status": int(result.status),
        "message": result.message, "n_vars": 3 * horizon, "n_cons": horizon,
    }
    if result.success:
        x = result.x[:horizon].copy()
        y = result.x[horizon:2 * horizon].copy()
        solution.update({
            "x": x, "y": y, "production": x + y,
            "inv_nominal": result.x[2 * horizon:].copy(),
            "nominal_cost": float(result.fun),
        })
    return solution


def export_results(
    params: Mapping[str, Any], solution: Mapping[str, Any],
    out_dir: str | Path = RESULTS_DIR,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Write evaluator-compatible nominal CSVs; return plan rows and summary.

    Only a successful solve_nominal result should be supplied. No test demand
    enters these outputs. Floating-point values are serialized without decimal
    rounding so fractional plans retain the solver's numerical precision.
    """
    if not solution["success"]:
        raise ValueError(f"Cannot export an unsuccessful solve: {solution['message']}")
    p = _validate_parameters(params)
    x, y, inv = solution["x"], solution["y"], solution["inv_nominal"]
    regular_cost = p["reg_cost"] * x
    overtime_cost = p["ot_cost"] * y
    holding_cost = p["holding_cost"] * inv
    previous = np.r_[p["initial_inventory"], inv[:-1]]
    shortage = np.maximum(p["nominal_demand"] - previous - x - y, 0.0)
    rows = []
    for t, month in enumerate(p["month"]):
        rows.append({
            "month": int(month), "x_regular": float(x[t]),
            "y_overtime": float(y[t]), "nominal_demand": float(p["nominal_demand"][t]),
            "total_production": float(x[t] + y[t]), "inv_nominal": float(inv[t]),
            "regular_cost": float(regular_cost[t]), "overtime_cost": float(overtime_cost[t]),
            "holding_cost": float(holding_cost[t]),
            "total_monthly_cost": float(regular_cost[t] + overtime_cost[t] + holding_cost[t]),
        })
    summary = {
        "model_type": "nominal", "status": "optimal",
        "nominal_cost": float(solution["nominal_cost"]),
        "regular_cost": float(regular_cost.sum()),
        "overtime_cost": float(overtime_cost.sum()), "holding_cost": float(holding_cost.sum()),
        "total_regular": float(x.sum()), "total_overtime": float(y.sum()),
        "total_production": float((x + y).sum()), "nominal_shortage": float(shortage.sum()),
        "average_inventory": float(inv.mean()), "maximum_inventory": float(inv.max()),
        "final_inventory": float(inv[-1]),
    }
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for filename, records in (("nominal_plan.csv", rows), ("nominal_summary.csv", [summary])):
        with (out_dir / filename).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(records[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
    return rows, summary


def print_summary(params: Mapping[str, Any], solution: Mapping[str, Any]) -> None:
    """Print solver status, monthly quantities and objective in shared units."""
    print(f"Nominal production planning: {solution['message']}")
    if not solution["success"]:
        return
    print(f"{'Month':>5} {'Demand':>10} {'Regular':>10} {'Overtime':>10} {'Total':>10} {'Inventory':>10}")
    for t, month in enumerate(params["month"]):
        print(f"{int(month):5d} {params['nominal_demand'][t]:10.3f} "
              f"{solution['x'][t]:10.3f} {solution['y'][t]:10.3f} "
              f"{solution['production'][t]:10.3f} {solution['inv_nominal'][t]:10.3f}")
    print(f"Optimal nominal cost: {solution['nominal_cost']:,.6f} cost units")
    print("Production and inventory are in lots (1 lot = 100 garments).")


def main(argv: list[str] | None = None) -> int:
    """Load shared parameters and solve; return a nonzero exit code on failure."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--params", type=Path, default=DEFAULT_PARAMS_PATH)
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)
    try:
        params = load_parameters(args.params)
        solution = solve_nominal(params)
    except (ValueError, TypeError, KeyError, IndexError, OSError) as error:
        parser.exit(2, f"Nominal model input error: {error}\n")
    print_summary(params, solution)
    if solution["success"]:
        try:
            _, summary = export_results(params, solution, args.out_dir)
        except OSError as error:
            parser.exit(1, f"Nominal model export error: {error}\n")
        print(f"Cost breakdown: regular={summary['regular_cost']:,.6f}, "
              f"overtime={summary['overtime_cost']:,.6f}, holding={summary['holding_cost']:,.6f}")
        print(f"Saved: {args.out_dir / 'nominal_plan.csv'}")
        print(f"Saved: {args.out_dir / 'nominal_summary.csv'}")
    return 0 if solution["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
