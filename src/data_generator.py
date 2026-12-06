"""
CENG 327 - Group 15 (Robust Optimization)
12-Month Textile Production and Inventory Planning Dataset Generator

Generates synthetic monthly parameters (`data/parameters.csv`) under bounded
demand uncertainty using a fixed random seed (`seed=42`) and provides a loader
helper (`load_parameters`) for optimization models.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, Union

import numpy as np

DEFAULT_SEED: int = 42
HORIZON: int = 12

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PARAMS_PATH = PROJECT_ROOT / "data" / "parameters.csv"

PARAMETER_COLUMNS = [
    "month",
    "nominal_demand",
    "demand_dev",
    "reg_cost",
    "ot_cost",
    "holding_cost",
    "shortage_penalty",
    "reg_capacity",
    "ot_capacity",
    "storage_capacity",
    "initial_inventory",
]


def generate_parameters(
    seed: int = DEFAULT_SEED,
    params_path: Union[str, Path] = DEFAULT_PARAMS_PATH,
) -> Dict[str, Union[np.ndarray, float, int]]:
    """Generate and save the 12-month textile factory parameter table."""
    rng = np.random.default_rng(seed)

    months = np.arange(1, HORIZON + 1, dtype=int)

    # Seasonal baseline textile demand (in lots; 1 lot = 100 apparel units):
    # Spring/Summer deliveries rise in Mar-May; Autumn/Winter peaks in Aug-Nov.
    seasonal_baseline = np.array(
        [95, 105, 125, 140, 130, 95, 90, 135, 155, 165, 150, 115], dtype=float
    )
    demand_jitter = rng.integers(-3, 4, size=HORIZON)
    nominal_demand = seasonal_baseline + demand_jitter

    # Bounded demand uncertainty percentages (+/-15% to +/-20% across seasons)
    uncertainty_pct = np.array(
        [0.15, 0.15, 0.18, 0.18, 0.16, 0.15, 0.15, 0.18, 0.20, 0.20, 0.18, 0.16],
        dtype=float,
    )
    demand_dev = np.round(nominal_demand * uncertainty_pct, 1)

    # Factory cost and capacity parameters
    reg_cost = np.full(HORIZON, 100.0)          # Regular shift cost per lot
    ot_cost = np.full(HORIZON, 155.0)           # Overtime / subcontracting cost per lot
    holding_cost = np.full(HORIZON, 8.0)        # Monthly inventory holding cost per lot
    shortage_penalty = np.full(HORIZON, 280.0)  # Unmet demand penalty per lot

    reg_capacity = np.full(HORIZON, 120.0)      # Regular shift monthly capacity (lots)
    ot_capacity = np.full(HORIZON, 65.0)        # Overtime monthly capacity (lots)
    storage_capacity = np.full(HORIZON, 550.0)  # Maximum warehouse storage capacity (lots)
    initial_inventory = 25.0                    # Initial inventory I_0 at t = 0 (lots)

    params_path = Path(params_path)
    params_path.parent.mkdir(parents=True, exist_ok=True)
    with params_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(PARAMETER_COLUMNS)
        for i in range(HORIZON):
            writer.writerow([
                int(months[i]),
                f"{nominal_demand[i]:.1f}",
                f"{demand_dev[i]:.1f}",
                f"{reg_cost[i]:.1f}",
                f"{ot_cost[i]:.1f}",
                f"{holding_cost[i]:.1f}",
                f"{shortage_penalty[i]:.1f}",
                f"{reg_capacity[i]:.1f}",
                f"{ot_capacity[i]:.1f}",
                f"{storage_capacity[i]:.1f}",
                f"{initial_inventory:.1f}",
            ])

    return {
        "horizon": HORIZON,
        "month": months,
        "nominal_demand": nominal_demand,
        "demand_dev": demand_dev,
        "reg_cost": reg_cost,
        "ot_cost": ot_cost,
        "holding_cost": holding_cost,
        "shortage_penalty": shortage_penalty,
        "reg_capacity": reg_capacity,
        "ot_capacity": ot_capacity,
        "storage_capacity": storage_capacity,
        "initial_inventory": initial_inventory,
    }


def load_parameters(
    params_path: Union[str, Path] = DEFAULT_PARAMS_PATH,
) -> Dict[str, Union[np.ndarray, float, int]]:
    """Read `data/parameters.csv` into standardized NumPy arrays and scalars."""
    params_path = Path(params_path)
    with params_path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    return {
        "horizon": len(rows),
        "month": np.array([int(r["month"]) for r in rows], dtype=int),
        "nominal_demand": np.array([float(r["nominal_demand"]) for r in rows], dtype=float),
        "demand_dev": np.array([float(r["demand_dev"]) for r in rows], dtype=float),
        "reg_cost": np.array([float(r["reg_cost"]) for r in rows], dtype=float),
        "ot_cost": np.array([float(r["ot_cost"]) for r in rows], dtype=float),
        "holding_cost": np.array([float(r["holding_cost"]) for r in rows], dtype=float),
        "shortage_penalty": np.array([float(r["shortage_penalty"]) for r in rows], dtype=float),
        "reg_capacity": np.array([float(r["reg_capacity"]) for r in rows], dtype=float),
        "ot_capacity": np.array([float(r["ot_capacity"]) for r in rows], dtype=float),
        "storage_capacity": np.array([float(r["storage_capacity"]) for r in rows], dtype=float),
        "initial_inventory": float(rows[0]["initial_inventory"]),
    }


def print_parameter_summary(params: Dict[str, Union[np.ndarray, float, int]]) -> None:
    """Print the 12-month parameter table and check capacity feasibility."""
    d_nom = params["nominal_demand"]
    d_dev = params["demand_dev"]
    reg_cap = params["reg_capacity"]
    ot_cap = params["ot_capacity"]
    w_cap = params["storage_capacity"]
    i0 = params["initial_inventory"]

    print("-" * 76)
    print(f" Textile Production & Inventory Parameters (seed={DEFAULT_SEED}, T={params['horizon']})")
    print("-" * 76)
    print(f"{'Month':>5} | {'Nom.Demand':>10} | {'Max Dev(+/-)':>12} | {'Interval [Min, Max]':>19} | {'Reg/OT Cap':>11} | {'Store Cap':>9}")
    print("-" * 76)
    for t in range(params["horizon"]):
        low = d_nom[t] - d_dev[t]
        high = d_nom[t] + d_dev[t]
        rng_str = f"[{low:5.1f}, {high:5.1f}]"
        cap_str = f"{reg_cap[t]:3.0f} / {ot_cap[t]:2.0f}"
        print(
            f"{params['month'][t]:5d} | {d_nom[t]:10.1f} | {d_dev[t]:12.1f} | "
            f"{rng_str:>19} | {cap_str:>11} | {w_cap[t]:9.1f}"
        )
    print("-" * 76)

    cum_max_supply = i0 + np.cumsum(reg_cap + ot_cap)
    cum_worst_demand = np.cumsum(d_nom + d_dev)
    min_supply_slack = float(np.min(cum_max_supply - cum_worst_demand))

    print(f" Total Annual Nominal Demand   : {np.sum(d_nom):7.1f} lots (Initial stock I_0 = {i0:.1f} lots)")
    print(f" Total Maximum Demand Deviation: {np.sum(d_dev):7.1f} lots")
    print(f" Min Cumulative Capacity Slack : +{min_supply_slack:6.1f} lots (Feasible across Gamma in [0, 12])")
    print(f" Saved parameter dataset to    : {DEFAULT_PARAMS_PATH.relative_to(PROJECT_ROOT)}")
    print("-" * 76)


if __name__ == "__main__":
    generate_parameters(seed=DEFAULT_SEED)
    loaded = load_parameters()
    print_parameter_summary(loaded)
