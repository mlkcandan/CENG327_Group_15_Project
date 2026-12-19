# Robust Production and Inventory Planning

**CENG 327 · Introduction to Scientific Computing · Group 15**

This project studies how protection against uncertain demand affects the cost and service performance of a 12-month production plan for a synthetic textile factory. Each plan specifies monthly regular and overtime production, subject to production and storage capacities. Quantities are measured in lots of 100 garments.

## Models and evaluation

- **Nominal LP.** Uses forecast demand to minimize regular production, overtime production, and inventory holding costs while meeting nominal demand.
- **Robust LP.** Uses budgeted demand uncertainty and an LP robust counterpart to minimize worst-case production and holding costs while enforcing inventory bounds across the model's uncertainty set. The uncertainty budget Γ ranges from 0 to 12. Both models use SciPy's `linprog` with HiGHS.
- **Held-out evaluation.** Evaluates all 14 fixed plans on the same 1,000 demand trajectories. Unfilled demand is recorded as lost sales and charged a shortage penalty. Ending inventory carries over to the following month, and storage-capacity exceedances are recorded separately.

The model inputs are synthetic. The included `data/parameters.csv` stores nominal demand, maximum deviations, costs, capacities, and initial inventory. The parameter generator uses seed 42. The evaluator uses seed 42 in its own generator to draw independent monthly deviations uniformly within the specified bounds. These test scenarios are reserved for evaluation. A test trajectory may fall outside the uncertainty set for a given Γ.

## Run the project

Run these commands in the repository root. Python 3.10 or later is recommended. Dependencies are listed in [requirements.txt](requirements.txt).

```bash
python -m pip install -r requirements.txt
python main.py
python -m src.visualize
```

`main.py` loads the supplied parameters, generating them if the CSV is missing. It then solves the nominal and robust models, prints the evaluation summary, and rewrites the scenario and result CSVs. The visualization command reads the evaluation summary and saves two PNGs. Run the commands in order when regenerating results and figures.

To run the existing tests:

```bash
python -m unittest discover -s tests
```

## Files and outputs

| Path | Contents |
| --- | --- |
| [main.py](main.py) | Data, solver, and evaluation workflow |
| [src/](src/) | Data generation, nominal LP, robust LP, evaluation, and visualization |
| [tests/](tests/) | Automated tests for the nominal LP and its integration, plus the nominal LP validation record |
| [data/parameters.csv](data/parameters.csv) | Synthetic factory parameters for 12 months |
| [data/test_scenarios.csv](data/test_scenarios.csv) | Test demand and standardized deviation by scenario and month |
| [results/nominal_plan.csv](results/nominal_plan.csv), [results/nominal_summary.csv](results/nominal_summary.csv) | Nominal monthly plan and nominal objective |
| [results/robust_plans.csv](results/robust_plans.csv), [results/robust_summary.csv](results/robust_summary.csv) | Monthly plans and optimization costs by Γ |
| [results/evaluation_results.csv](results/evaluation_results.csv), [results/evaluation_summary.csv](results/evaluation_summary.csv) | Scenario-level outcomes and aggregate test metrics |
| [results/figures/](results/figures/) | Cost, shortage, and inventory comparison plots, plus terminal screenshots of the nominal LP, robust LP, and scenario evaluation |
| [docs/](docs/) | Multiple-choice exam questions in Markdown, with correct answers and explanations |
| [report.tex](report.tex) | LaTeX source for the project report |

## Program screenshots

These PNGs are manual captures of the terminal output from `python main.py`.

| Screenshot | What it shows |
| --- | --- |
| [Nominal LP output](results/figures/nominal_output.png) | The 12-month production and inventory plan and its optimal nominal cost |
| [Robust LP output](results/figures/robust_output.png) | Optimization results for uncertainty budgets from 0 to 12 |
| [Evaluation output](results/figures/evaluation_output.png) | Nominal and robust plan results on the same 1,000 held-out scenarios |

The two comparison plots, `test_costs.png` and `service_and_inventory.png`,
are generated separately by `python -m src.visualize`.

## Main findings

| Plan | Mean test cost | Maximum observed test cost | Scenarios with a shortage |
| --- | ---: | ---: | ---: |
| Nominal | 160,933.18 | 194,755.64 | 68.3% |
| Γ = 3 | 171,436.21 | 182,587.19 | 3.5% |
| Γ = 6 | 185,719.93 | 192,162.94 | 0.0% |

In this sample, Γ = 3 gives the lowest maximum observed test cost, while Γ = 6 is the smallest tested budget with zero observed shortages. The maximum observed cost comes from the 1,000 test scenarios. The robust optimization objective in `robust_summary.csv` comes from the uncertainty set for the corresponding Γ.

See the [cost figure](results/figures/test_costs.png) and the [service and inventory figure](results/figures/service_and_inventory.png) for all budgets.

## Group Members

| Member | Name | Student ID |
| --- | --- | --- |
| 1 | Melek Candan | 23050111075 |
| 2 | Burak Semih Bileci | 24050111013 |
| 3 | Beyza Yıldırım | 23050111010 |
| 4 | Meryem Bulut | 23050111006 |
| 5 | Berrak Kırık | 23050111046 |

See the **Individual Contributions** section of the [project report](report.tex)
for each member's contributions.
