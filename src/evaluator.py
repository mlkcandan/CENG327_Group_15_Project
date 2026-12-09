"""Member 4: evaluate nominal and robust production plans on common scenarios.

Run from the project root with:
    python src/evaluator.py

The module does not build or solve an optimization model. It only evaluates
fixed plans supplied by Member 2 and Member 3.
"""

import csv
from pathlib import Path

import numpy as np

try:
    from src.data_generator import load_parameters
except ImportError:
    from data_generator import load_parameters


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RESULTS_DIR = PROJECT_ROOT / "results"
SCENARIOS_FILE = DATA_DIR / "test_scenarios.csv"
ROBUST_PLANS_FILE = RESULTS_DIR / "robust_plans.csv"
NOMINAL_PLAN_FILE = RESULTS_DIR / "nominal_plan.csv"

N_TEST_SCENARIOS = 1_000
RANDOM_SEED = 42
GAMMA_VALUES = range(13)
TOLERANCE = 1e-7


def read_csv(path):
    """Read a CSV file and return its column names and rows."""
    if not path.exists():
        raise FileNotFoundError(f"Required file not found: {path}")
    with path.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames:
            raise ValueError(f"CSV file has no header: {path}")
        return reader.fieldnames, list(reader)


def write_csv(path, rows):
    """Write dictionaries to a CSV file."""
    if not rows:
        raise ValueError(f"No data to write to {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def validate_plan(plan, params, name):
    """Check production quantities against the shared monthly capacities."""
    horizon = params["horizon"]
    regular = np.asarray(plan["x_regular"], dtype=float)
    overtime = np.asarray(plan["y_overtime"], dtype=float)

    if regular.shape != (horizon,) or overtime.shape != (horizon,):
        raise ValueError(f"{name} must contain {horizon} monthly production values.")
    if not np.all(np.isfinite(regular)) or not np.all(np.isfinite(overtime)):
        raise ValueError(f"{name} contains a non-finite production value.")
    if np.any(regular < -TOLERANCE) or np.any(overtime < -TOLERANCE):
        raise ValueError(f"{name} contains negative production quantities.")
    if np.any(regular > params["reg_capacity"] + TOLERANCE):
        raise ValueError(f"{name} exceeds regular production capacity.")
    if np.any(overtime > params["ot_capacity"] + TOLERANCE):
        raise ValueError(f"{name} exceeds overtime production capacity.")


def load_robust_plans(params):
    """Load Member 3's plans for Gamma = 0, 1, ..., 12."""
    try:
        columns, rows = read_csv(ROBUST_PLANS_FILE)
    except FileNotFoundError as error:
        raise FileNotFoundError(
            "Robust plans are missing. Run 'python src/robust_model.py' first."
        ) from error

    required = {"gamma", "month", "x_regular", "y_overtime"}
    if not required.issubset(columns):
        raise ValueError(f"robust_plans.csv must contain columns: {sorted(required)}")

    months = params["month"].tolist()
    plan_rows = {}
    for row in rows:
        gamma = int(row["gamma"])
        month = int(row["month"])
        plan_rows.setdefault(gamma, {})
        if month in plan_rows[gamma]:
            raise ValueError(f"Duplicate row for Gamma={gamma}, month={month}.")
        plan_rows[gamma][month] = (
            float(row["x_regular"]),
            float(row["y_overtime"]),
        )

    if set(plan_rows) != set(GAMMA_VALUES):
        raise ValueError(
            "robust_plans.csv must contain every Gamma value from 0 to 12."
        )

    plans = {}
    for gamma in GAMMA_VALUES:
        if set(plan_rows[gamma]) != set(months):
            raise ValueError(f"Gamma={gamma} must contain exactly months {months}.")
        plan = {
            "x_regular": np.array([plan_rows[gamma][m][0] for m in months]),
            "y_overtime": np.array([plan_rows[gamma][m][1] for m in months]),
        }
        validate_plan(plan, params, f"Robust plan Gamma={gamma}")
        plans[gamma] = plan

    return plans


def load_nominal_plan(params):
    """Load Member 2's plan when results/nominal_plan.csv is available.

    Expected columns: month, x_regular, y_overtime. The file is optional until
    Member 2 provides the nominal optimization result.
    """
    if not NOMINAL_PLAN_FILE.exists():
        return None

    columns, rows = read_csv(NOMINAL_PLAN_FILE)
    required = {"month", "x_regular", "y_overtime"}
    if not required.issubset(columns):
        raise ValueError(f"nominal_plan.csv must contain columns: {sorted(required)}")

    monthly = {}
    for row in rows:
        month = int(row["month"])
        if month in monthly:
            raise ValueError(f"Duplicate nominal-plan row for month={month}.")
        monthly[month] = (float(row["x_regular"]), float(row["y_overtime"]))

    months = params["month"].tolist()
    if set(monthly) != set(months):
        raise ValueError(f"nominal_plan.csv must contain exactly months {months}.")

    plan = {
        "x_regular": np.array([monthly[m][0] for m in months]),
        "y_overtime": np.array([monthly[m][1] for m in months]),
    }
    validate_plan(plan, params, "Nominal plan")
    return plan


def generate_test_scenarios(params):
    """Generate 1,000 reproducible demand scenarios within monthly bounds."""
    rng = np.random.default_rng(RANDOM_SEED)
    horizon = params["horizon"]
    zeta = rng.uniform(-1.0, 1.0, size=(N_TEST_SCENARIOS, horizon))
    demand = params["nominal_demand"][None, :] + params["demand_dev"][None, :] * zeta
    return zeta, demand


def save_test_scenarios(params, zeta, demand):
    """Save the common test set in one row per scenario and month."""
    rows = []
    for scenario in range(N_TEST_SCENARIOS):
        for t, month in enumerate(params["month"]):
            rows.append(
                {
                    "scenario_id": scenario + 1,
                    "month": int(month),
                    "zeta": round(float(zeta[scenario, t]), 8),
                    "realized_demand": round(float(demand[scenario, t]), 6),
                    "seed": RANDOM_SEED,
                }
            )
    write_csv(SCENARIOS_FILE, rows)


def evaluate_plan(params, plan, demand_scenarios, model_type, gamma=None):
    """Evaluate one fixed plan over all scenarios using the Lost Sales policy."""
    n_scenarios, horizon = demand_scenarios.shape
    production_cost = float(
        np.sum(
            params["reg_cost"] * plan["x_regular"]
            + params["ot_cost"] * plan["y_overtime"]
        )
    )

    inventory = np.full(n_scenarios, params["initial_inventory"], dtype=float)
    total_shortage = np.zeros(n_scenarios)
    total_fulfilled = np.zeros(n_scenarios)
    total_holding_cost = np.zeros(n_scenarios)
    total_shortage_cost = np.zeros(n_scenarios)
    inventory_sum = np.zeros(n_scenarios)
    stockout_months = np.zeros(n_scenarios, dtype=int)
    storage_violation_months = np.zeros(n_scenarios, dtype=int)
    storage_excess = np.zeros(n_scenarios)

    for t in range(horizon):
        available = inventory + plan["x_regular"][t] + plan["y_overtime"][t]
        demand = demand_scenarios[:, t]
        fulfilled = np.minimum(available, demand)
        shortage = np.maximum(demand - available, 0.0)
        ending_inventory = np.maximum(available - demand, 0.0)

        excess = np.maximum(ending_inventory - params["storage_capacity"][t], 0.0)
        total_fulfilled += fulfilled
        total_shortage += shortage
        total_holding_cost += params["holding_cost"][t] * ending_inventory
        total_shortage_cost += params["shortage_penalty"][t] * shortage
        inventory_sum += ending_inventory
        stockout_months += shortage > TOLERANCE
        storage_violation_months += excess > TOLERANCE
        storage_excess += excess

        # Carry the calculated stock forward. Any storage-capacity excess is
        # separately counted as a violation; the project defines no disposal rule.
        inventory = ending_inventory

    total_cost = production_cost + total_holding_cost + total_shortage_cost
    total_demand = np.sum(demand_scenarios, axis=1)
    average_inventory = inventory_sum / horizon
    scenario_fill_rate = 100.0 * total_fulfilled / total_demand

    scenario_rows = []
    for i in range(n_scenarios):
        scenario_rows.append(
            {
                "model_type": model_type,
                "gamma": "" if gamma is None else gamma,
                "scenario_id": i + 1,
                "total_cost": round(float(total_cost[i]), 6),
                "production_cost": round(production_cost, 6),
                "holding_cost": round(float(total_holding_cost[i]), 6),
                "shortage_cost": round(float(total_shortage_cost[i]), 6),
                "shortage_lots": round(float(total_shortage[i]), 6),
                "average_inventory_lots": round(float(average_inventory[i]), 6),
                "stockout_months": int(stockout_months[i]),
                "storage_violation_months": int(storage_violation_months[i]),
                "storage_excess_lots": round(float(storage_excess[i]), 6),
                "fill_rate_pct": round(float(scenario_fill_rate[i]), 6),
            }
        )

    summary = {
        "model_type": model_type,
        "gamma": "" if gamma is None else gamma,
        "test_scenarios": n_scenarios,
        "mean_total_cost": round(float(np.mean(total_cost)), 6),
        "worst_case_test_cost": round(float(np.max(total_cost)), 6),
        "mean_production_cost": round(production_cost, 6),
        "mean_holding_cost": round(float(np.mean(total_holding_cost)), 6),
        "mean_shortage_cost": round(float(np.mean(total_shortage_cost)), 6),
        "mean_shortage_lots": round(float(np.mean(total_shortage)), 6),
        "mean_inventory_lots": round(float(np.mean(average_inventory)), 6),
        "mean_stockout_months": round(float(np.mean(stockout_months)), 6),
        "shortage_scenario_rate_pct": round(
            100.0 * np.mean(total_shortage > TOLERANCE), 4
        ),
        "shortage_month_violation_rate_pct": round(
            100.0 * np.sum(stockout_months) / (n_scenarios * horizon), 4
        ),
        "fill_rate_pct": round(
            100.0 * np.sum(total_fulfilled) / np.sum(total_demand), 6
        ),
        "storage_violation_scenario_rate_pct": round(
            100.0 * np.mean(storage_violation_months > 0), 4
        ),
        "storage_violation_month_rate_pct": round(
            100.0 * np.sum(storage_violation_months) / (n_scenarios * horizon), 4
        ),
        "mean_storage_excess_lots": round(float(np.mean(storage_excess)), 6),
    }

    return scenario_rows, summary


def evaluate_all_plans(params, robust_plans, demand_scenarios, nominal_plan=None):
    """Evaluate the nominal plan (if supplied) and all robust plans."""
    all_results = []
    all_summaries = []

    if nominal_plan is not None:
        results, summary = evaluate_plan(
            params, nominal_plan, demand_scenarios, "nominal"
        )
        all_results.extend(results)
        all_summaries.append(summary)

    for gamma, plan in sorted(robust_plans.items()):
        results, summary = evaluate_plan(
            params, plan, demand_scenarios, "robust", gamma
        )
        all_results.extend(results)
        all_summaries.append(summary)

    return all_results, all_summaries


def print_summary(rows):
    """Print the main Member 4 evaluation metrics."""
    print("\nMEMBER 4 - TEST AND EVALUATION (1,000 scenarios, seed=42)")
    print("=" * 108)
    print(
        f"{'Model':<9} {'Gamma':>5} {'Mean cost':>13} {'Worst cost':>13} "
        f"{'Mean shortage':>14} {'Stockout %':>11} {'Mean stock':>12}"
    )
    print("-" * 108)
    for row in rows:
        gamma = "-" if row["gamma"] == "" else str(row["gamma"])
        print(
            f"{row['model_type']:<9} {gamma:>5} "
            f"{row['mean_total_cost']:13,.2f} "
            f"{row['worst_case_test_cost']:13,.2f} "
            f"{row['mean_shortage_lots']:14,.3f} "
            f"{row['shortage_scenario_rate_pct']:10.2f}% "
            f"{row['mean_inventory_lots']:12,.2f}"
        )
    print("=" * 108)


def run_evaluation():
    """Run Member 4's scenario generation and plan evaluation workflow."""
    params = load_parameters()
    robust_plans = load_robust_plans(params)
    nominal_plan = load_nominal_plan(params)

    zeta, demand_scenarios = generate_test_scenarios(params)
    save_test_scenarios(params, zeta, demand_scenarios)

    results, summaries = evaluate_all_plans(
        params, robust_plans, demand_scenarios, nominal_plan
    )

    write_csv(RESULTS_DIR / "evaluation_results.csv", results)
    write_csv(RESULTS_DIR / "evaluation_summary.csv", summaries)
    print_summary(summaries)

    if nominal_plan is None:
        print("NOTE: nominal_plan.csv not found; only robust plans were evaluated.")
    print("Saved: data/test_scenarios.csv")
    print("Saved: results/evaluation_results.csv")
    print("Saved: results/evaluation_summary.csv")


if __name__ == "__main__":
    run_evaluation()
