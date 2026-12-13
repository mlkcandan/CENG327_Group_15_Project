"""Member 5: visualize the performance of nominal and robust production plans.

Run from the project root with:
    python -m src.visualize

The module reads the evaluation summary and generates plots comparing test
costs, shortages, and inventory across the nominal plan and the robust plans.
"""

import csv
from pathlib import Path

from matplotlib.figure import Figure


RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"


def generate_figures(results_dir: Path = RESULTS_DIR) -> list[Path]:
    """Plot held-out costs and service outcomes against the nominal plan."""
    with (results_dir / "evaluation_summary.csv").open(
        newline="", encoding="utf-8"
    ) as file:
        rows = list(csv.DictReader(file))

    nominal, = [row for row in rows if row["model_type"] == "nominal"]
    robust = sorted(
        (row for row in rows if row["model_type"] == "robust"),
        key=lambda row: float(row["gamma"]),
    )
    gammas = [float(row["gamma"]) for row in robust]
    if gammas != list(range(13)):
        raise ValueError("Expected one evaluation row for each Gamma from 0 to 12.")

    figures_dir = results_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)
    output_paths = []
    figure_specs = [
        (
            "test_costs.png",
            "Costs across 1,000 held-out demand scenarios",
            [
                ("mean_total_cost", "Mean cost", "Cost units"),
                ("worst_case_test_cost", "Maximum observed cost", "Cost units"),
            ],
        ),
        (
            "service_and_inventory.png",
            "Service and inventory across 1,000 held-out demand scenarios",
            [
                ("shortage_scenario_rate_pct", "Scenarios with a shortage", "Percent"),
                ("mean_shortage_lots", "Mean annual shortage", "Lots"),
                ("mean_inventory_lots", "Mean month-end inventory", "Lots"),
            ],
        ),
    ]

    for filename, title, metrics in figure_specs:
        figure = Figure(figsize=(11, 2.5 * len(metrics)), layout="constrained")
        axes = figure.subplots(len(metrics), 1, sharex=True)
        figure.suptitle(title, fontsize=15, fontweight="bold")
        for axis, (column, metric_title, units) in zip(axes, metrics):
            axis.plot(
                gammas,
                [float(row[column]) for row in robust],
                color="#105C86",
                marker="o",
                label="Robust plans",
            )
            axis.axhline(
                float(nominal[column]),
                color="#B45022",
                linestyle="--",
                label="Nominal LP",
            )
            axis.set_title(metric_title, loc="left", fontsize=11)
            axis.set_ylabel(units)
            axis.grid(axis="y", alpha=0.25)
            axis.ticklabel_format(axis="y", style="plain")
        axes[0].legend(loc="best", frameon=False)
        axes[-1].set_xlabel("Uncertainty budget (Gamma)")
        axes[-1].set_xticks(gammas)
        path = figures_dir / filename
        figure.savefig(path, dpi=200)
        output_paths.append(path)

    return output_paths


if __name__ == "__main__":
    for figure_path in generate_figures():
        print(f"Saved: {figure_path}")
