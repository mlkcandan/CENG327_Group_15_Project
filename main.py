"""Member 5: integrate the production planning and evaluation workflow.

Run from the project root with:
    python main.py

The script loads or generates the factory parameters, solves the nominal
and robust models, and evaluates all 14 plans on the same 1,000 held-out
demand scenarios. The model and evaluation modules save their results as CSV files.
"""

from src import data_generator, evaluator, nominal_model, robust_model


def main() -> None:
    print("\n[1/4] Preparing factory parameters")
    if not data_generator.DEFAULT_PARAMS_PATH.exists():
        data_generator.generate_parameters()
    params = data_generator.load_parameters()

    print("\n[2/4] Solving the nominal LP")
    nominal = nominal_model.solve_nominal(params)
    if not nominal["success"]:
        raise SystemExit(f"Nominal LP failed: {nominal['message']}")
    nominal_model.export_results(params, nominal)
    nominal_model.print_summary(params, nominal)

    print("\n[3/4] Solving the robust LPs")
    robust_solutions = robust_model.solve_gamma_sweep(
        params, gammas=evaluator.GAMMA_VALUES
    )
    for solution in robust_solutions:
        if not solution["success"]:
            raise SystemExit(
                f"Robust LP failed at Gamma={solution['gamma']}: {solution['message']}"
            )
    robust_model.export_results(params, robust_solutions)
    robust_model.print_summary(robust_solutions)

    print("\n[4/4] Evaluating the plans on the shared test scenarios")
    evaluator.run_evaluation()


if __name__ == "__main__":
    main()
