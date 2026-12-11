# Member 2: nominal model and validation record

## Scope and provenance

The repository at `4aa6897` was audited before implementation: all tracked
files, branch/remotes/history/identity, requirements, ignore rules, the model
PDF, parameter CSV, data loader, robust model, evaluator, existing results and
report template. The feature branch was based on the fetched `origin/main`.
No data generator, robust model, evaluator, shared data or existing results were
edited. Only the Introduction in `report.tex` belongs to this contribution.
There was no existing exam-question convention.

This contribution was developed with AI assistance. The implementation,
mathematical checks and measured results are provided for review; this note
does not claim unaided authorship or experimental results beyond the checks
described below.

## Mathematical model

For periods `t = 1,...,T`, let `x_t`, `y_t` and `I_t` denote regular production,
overtime/subcontract production and ending inventory. Minimize

```text
sum_t (reg_cost_t*x_t + ot_cost_t*y_t + holding_cost_t*I_t)
```

subject to

```text
I_(t-1) + x_t + y_t - I_t = nominal_demand_t
0 <= x_t <= reg_capacity_t
0 <= y_t <= ot_capacity_t
0 <= I_t <= storage_capacity_t
I_0 = initial_inventory
```

Substituting the balance equations gives exactly the cumulative inventory in
Section 3.2 of `docs/Problem_Definition_and_Mathematical_Model.pdf`. The explicit
LP has `3*T` continuous variables and `T` equalities plus variable bounds.
It imposes neither terminal stock nor disposal nor shortage. Initial inventory
is given stock, without a purchase charge; holding cost applies to ending stock
including the final period. A lot is 100 garments. Monetary values are project
cost units, not an assumed currency. Test scenarios never enter the LP.

## API and outputs

```python
from src.data_generator import load_parameters
from src.nominal_model import solve_nominal, export_results

params = load_parameters()
solution = solve_nominal(params)
if not solution["success"]:
    raise RuntimeError(solution["message"])
export_results(params, solution)  # writes only the two nominal CSV files
```

`solve_nominal` uses `scipy.optimize.linprog(method="highs")`. Shared names are
used without a second parameter vocabulary. Successful results contain `x`,
`y`, `production`, `inv_nominal`, `nominal_cost`, solver `status`, `message`,
`success`, `n_vars` and `n_cons`, compatible with the robust module's naming.
Invalid inputs raise `ValueError`; solver failures return `success=False`
without plan/objective fields. SciPy status 2 denotes infeasibility. This API
can be imported by a future driver; Member 5's driver is outside this scope.

Finite nonnegative demand, costs, capacities and scalar initial inventory,
positive integral horizon, matching one-dimensional arrays and strictly
increasing positive integral month labels are checked. Optional uncertainty
and shortage-penalty arrays are checked if present but do not enter the model.
Zero costs/capacities are valid. A capacity is an upper bound at period end;
initial stock can exceed the first storage limit if demand consumes the excess.
The loader's own CSV-parsing behavior is preserved.

`results/nominal_plan.csv` includes evaluator-required columns `month`,
`x_regular`, `y_overtime`, and demand, total production, nominal inventory,
regular/overtime/holding costs and total monthly cost. The summary contains
the optimal objective, cost components, production totals, nominal shortage
and average/maximum/final inventory. Floats are not rounded for CSV export.
CLI exit codes are 0 (success), 1 (solver/export failure), 2 (input error).

## Measured nominal solution

HiGHS returned optimal status 0. The nominal objective is **152798.0**:

| Component | Cost units |
| --- | ---: |
| Regular production | 140800.0 |
| Overtime production | 10230.0 |
| Holding | 1768.0 |

Regular production totals 1408 lots; overtime 66 lots; production 1474 lots.
Initial stock 25 plus production equals nominal demand 1499, with final stock
zero. Monthly ending inventory is `[23,36,30,10,0,22,55,39,6,0,0,0]`; its mean is
18.4166666667 lots and maximum 55 lots. Nominal shortage is zero. The monthly
production and cost breakdown is in the two nominal CSVs.

## Mathematical and integration verification

All **25 tests** pass with Python 3.12.3, NumPy 2.5.5 and SciPy 1.18.1:
15 core mathematical/input tests, four CSV/CLI tests and six integration tests.
There were no pre-existing automated tests. Tests cover actual-data feasibility
and a dual lower-bound certificate of optimality, an analytically solved
two-period instance, binding storage/production capacities, balance in every
period, independent cost reconstruction, fractional quantities, initial stock,
zero demand/cost/capacity, single-period cases, infeasible supply/timing/storage,
malformed inputs, solver failure, input immutability and scenario independence.

The baseline and the freshly solved robust model at Gamma=0 both have cost
152798.0, a difference of zero. At Gamma=0 the uncertainty set is the singleton
nominal demand: the inventory protection and worst-case holding premium can
both be zero. The robust dual permits beta=rho=0 and sufficiently large
nonnegative alpha/pi (which have no upper bounds), proving equivalence after
projection onto production variables.
Both plans independently satisfy balance, capacities and recomputed costs.
Four additional small instances and an infeasible case are cross-checked;
production vectors need not be identical for multiple optima. All 13 recorded
robust production plans also pass independent budget-set feasibility and cost
checks, and fresh objective values match their recorded summaries.

Integration uses `load_nominal_plan`, `evaluate_plan`, `evaluate_all_plans`,
`write_csv` and `print_summary` without changing their implementation. One
nominal plan and 13 robust plans yield 14000 evaluation rows and 14 summaries,
with the baseline tagged `model_type=nominal`, empty Gamma. All evaluation
exports go to temporary directories. Existing scenarios/results are compared
byte for byte before and after integration.

The existing 1000 persisted scenarios are read only after solving. Using the
persisted, six-decimal demand values, the nominal baseline has:

| Held-out metric | Value |
| --- | ---: |
| Mean total cost | 160933.179531 |
| Maximum observed cost | 194755.636208 |
| Production cost | 151030.0 |
| Mean holding cost | 2903.047563 |
| Mean shortage cost | 7000.131968 |
| Mean shortage, lots | 25.000471 |
| Scenarios with any shortage, percent | 68.3 |
| Mean ending inventory, lots | 30.240079 |
| Fill rate, percent | 98.330550 |
| Scenarios with storage violation, percent | 0.0 |

Each scenario's lost-sales cost/shortage is checked by a separate scalar
simulation. Shortage is discarded each month, not backlogged. Evaluation
shortage costs are separate from the nominal objective. Sample maximum cost
is not a theoretical robust worst-case value. No empirical zero-shortage
observation is treated as a universal guarantee.

## Findings outside Member 2's scope (no corrections applied)

Line numbers below refer to the existing members' source files at `4aa6897`.

### F1: reported robust inventory extrema can be loose bounds

In `src/robust_model.py`, `solve_robust`, lines 152--160, the reported
`inv_worst_low/high` use feasible dual protection variables. The LP need not
minimize those auxiliary variables when inventory constraints are slack.
Therefore their protection can exceed the true maximum cumulative demand
deviation. The LP formulation and its projected feasible production set remain
correct, but exported bounds need not be attainable extrema.

Evidence: `results/robust_plans.csv`, line 2 (Gamma=0, month 1), reports nominal
inventory 23 and extrema 9.2/36.8. Gamma=0 permits only nominal demand, so both
true extrema must be 23. Stored extrema differ from exact values for Gamma 0
and 2--12; maximum absolute discrepancies in lots are:

| Gamma | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Error | 13.8 | 0 | 2.5 | 13.8 | 27.6 | 36.2 | 36.2 | 36.2 | 13 | 26 | 27.3 | 27.3 | 27.3 |

A fresh Gamma=0 solve reports the exact values in this environment; other
budgets still exhibit loose extrema. Solver-dependent auxiliary choices explain
why regeneration need not reproduce these metadata columns. The production
plans and objective values passed independent verification.

Suggested owner correction: compute exact protection after solving using the
existing `_top_gamma_sum(demand_dev[:t+1], gamma)`, as `verify_solution` already
does at lines 185--196, and export nominal inventory plus/minus that protection.
This would correct the reported extrema without changing the LP.

### F2: persisted scenarios and original evaluation use different precision

In `src/evaluator.py`, `save_test_scenarios`, line 171, demand is rounded to
six decimal places. `run_evaluation`, lines 327--331, evaluates the unrounded
array. Re-evaluating the CSV therefore cannot reproduce every original result
digit. This is a precision/provenance issue, not a nominal-model error.

The original integration test failed after 25 tests (one failure): Gamma=4
`worst_case_test_cost` was 183007.738760 from persisted scenarios versus
183007.738738 in the existing summary, a difference 0.000022 exceeding the
test's unjustified 0.000020 threshold. The largest observed difference over
all 13 budgets is 0.000022; mean cost differences are at most 0.000002.

For per-period demand rounding error eps=0.5e-6, the lost-sales recurrence
`I_t=max(I_(t-1)+production_t-d_t,0)` gives inventory error at most `t*eps`
by induction, because `max(.,0)` is 1-Lipschitz. The same bound applies to
period shortage. Thus holding-cost error is at most
`eps*sum_t(t*h_t)=0.000312`, shortage-cost error at most
`eps*sum_t(t*p_t)=0.010920`, total-cost error at most **0.011232**, plus
0.000001 for two rounded output comparisons and a small floating-point margin.
The maximum over scenarios and the mean inherit this uniform bound. The
Member 2 test now applies these separate, analytically derived cost budgets;
non-cost comparisons and independent same-input cost checks are preserved.
No assertion was removed, no test skipped and no existing output changed.

Suggested owner correction: persist full precision demands or load the saved
CSV for evaluation, so the artifact and evaluated data are identical.

### F3: report wording overstates the nominal guarantee

The Methodology text following its nominal LP (original lines 76--79) says a
plan is optimal "only if" demand equals the forecast. What is justified is a
guarantee of optimality under nominal demand; some changed demand instances
can retain the same optimum. Also, a positive deviation in a zero-stock month
causes a stockout if other demands remain nominal; preceding negative
deviations may leave a buffer. These statements were not edited.

Suggested owner correction: replace "only if" with "is guaranteed optimal for"
and qualify the stockout example with "when other demands remain nominal".
The report's title, authors, abstract and other placeholder sections still need
their respective owners' contributions.

## Reproduction and limitations

From the repository root, with the existing environment:

```bash
.venv/bin/python -m src.nominal_model
.venv/bin/python src/nominal_model.py --out-dir /tmp/member2-nominal
.venv/bin/python -m unittest discover -s tests -v
git diff --check
```

To run only held-out integration without modifying shared artifacts:

```bash
.venv/bin/python -m unittest discover -s tests -p test_nominal_integration.py -v
```

Do not use the evaluator's default executable workflow for this protected
audit: it regenerates shared scenarios and overwrites evaluation results.
No driver, visualization or other Member 5 responsibility is implemented.
Requirements remain unchanged; unittest adds no dependencies. Existing broad
dependency lower bounds do not pin an exact environment. Different solvers
may choose different optimal production vectors; objective/feasibility checks
are the mathematical contract. Small residuals are assessed with absolute
tolerance 1e-7, and 1e-9 in the analytical fractional test.

No LaTeX compiler (`pdflatex`, `latexmk`, `tectonic`) or linter was available.
Only structural syntax, citation-key and section-preservation checks were
possible; PDF typesetting/overfull boxes remain unverified. Compile twice with
`pdflatex -output-directory=/tmp/member2-report report.tex` once TeX is available
(create that directory first). No dependencies or TeX distribution were added.
