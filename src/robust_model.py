"""
robust_model.py  -  CENG327 Group 15, Member 3
Budgeted Robust Counterpart LP (Bertsimas & Sim, 2004) for the 12-month
production & inventory planning problem defined by Member 1
("Problem Definition and Mathematical Model", Section 3.3).

Notation (same as Member 1's document)
    x_t  : regular-shift production          0 <= x_t <= K_reg,t
    y_t  : overtime / subcontract production  0 <= y_t <= K_ot,t
    I_t(x,y,d) = I0 + sum_{k<=t}(x_k + y_k) - sum_{k<=t} d_k
    H_k  = sum_{t=k..T} h_t   (cumulative holding-cost weight)

Uncertainty set
    U(Gamma) = { d : d_t = dnom_t + ddev_t * z_t, |z_t| <= 1, sum_t |z_t| <= Gamma }

Robust counterpart (exact LP after dualising the inner maximisations)
    min  sum_t [ c_reg x_t + c_ot y_t + h_t I_t(x,y,dnom) ] + Gamma*pi + sum_k rho_k
    s.t. I0 + sum_{k<=t}(x_k+y_k) - Gamma*alpha_t - sum_{k<=t} beta_tk >= sum_{k<=t} dnom_k
         I0 + sum_{k<=t}(x_k+y_k) + Gamma*alpha_t + sum_{k<=t} beta_tk <= sum_{k<=t} dnom_k + W_t
         alpha_t + beta_tk >= ddev_k            (k <= t)
         pi + rho_k        >= H_k * ddev_k
         0 <= x_t <= K_reg,t ,  0 <= y_t <= K_ot,t ,  alpha, beta, pi, rho >= 0

    * Gamma*alpha_t + sum beta_tk  = worst-case cumulative demand deviation up to t
      (protects 0 <= I_t <= W_t for every d in U(Gamma)).
    * Gamma*pi + sum rho_k         = worst-case extra holding cost (demand low).
    * Gamma = 0  ->  nominal deterministic LP of Section 3.2.

The shortage penalty is NOT part of this model: inside U(Gamma) the robust plan
guarantees zero shortage. It is used only when plans are evaluated on held-out
test scenarios (Member 4).
"""

import csv
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

try:                                    # imported from main.py (project root)
    from src.data_generator import load_parameters
except ImportError:                     # run directly: python src/robust_model.py
    from data_generator import load_parameters

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"


# --------------------------------------------------------------------------- #
# Data: shared dict from Member 1's src/data_generator.load_parameters()
# --------------------------------------------------------------------------- #
def _prepare(params):
    """Map the shared parameter dict to the short symbols used in the model
    (same symbols as Member 1's document). Idempotent."""
    if "T" in params:
        return params
    return {
        "T": int(params["horizon"]),
        "month": params["month"],
        "d_nom": params["nominal_demand"],
        "d_dev": params["demand_dev"],
        "c_reg": params["reg_cost"],
        "c_ot": params["ot_cost"],
        "h": params["holding_cost"],
        "p_short": params["shortage_penalty"],
        "K_reg": params["reg_capacity"],
        "K_ot": params["ot_capacity"],
        "W": params["storage_capacity"],
        "I0": float(params["initial_inventory"]),
    }


# --------------------------------------------------------------------------- #
# Robust counterpart LP
# --------------------------------------------------------------------------- #
def _index_map(T):
    """Positions of each variable block in the LP vector."""
    idx = {"x": np.arange(0, T), "y": np.arange(T, 2 * T),
           "alpha": np.arange(2 * T, 3 * T)}
    pos, beta = 3 * T, {}
    for t in range(T):                       # beta_tk for k <= t
        for k in range(t + 1):
            beta[(t, k)] = pos
            pos += 1
    idx["beta"] = beta
    idx["pi"] = pos
    idx["rho"] = np.arange(pos + 1, pos + 1 + T)
    idx["n"] = pos + 1 + T
    return idx


def solve_robust(params, gamma):
    """Solve the budgeted robust LP for one value of Gamma in [0, T].
    `params` is the dict returned by src.data_generator.load_parameters()."""
    P = _prepare(params)
    T = P["T"]
    idx, n = _index_map(T), _index_map(T)["n"]
    H = np.cumsum(P["h"][::-1])[::-1]        # H_k = sum_{t>=k} h_t
    cum_dnom = np.cumsum(P["d_nom"])

    # ---- objective --------------------------------------------------------
    # sum_t h_t I_t(dnom) = sum_k H_k (x_k + y_k) + const
    c = np.zeros(n)
    c[idx["x"]] = P["c_reg"] + H
    c[idx["y"]] = P["c_ot"] + H
    c[idx["pi"]] = gamma
    c[idx["rho"]] = 1.0
    const = float(np.sum(P["h"] * (P["I0"] - cum_dnom)))

    A, b = [], []
    for t in range(T):
        prod = np.zeros(n)                   # sum_{k<=t} (x_k + y_k)
        prod[idx["x"][: t + 1]] = 1.0
        prod[idx["y"][: t + 1]] = 1.0
        prot = np.zeros(n)                   # Gamma*alpha_t + sum_k beta_tk
        prot[idx["alpha"][t]] = gamma
        for k in range(t + 1):
            prot[idx["beta"][(t, k)]] = 1.0

        # robust non-negativity:  -prod + prot <= I0 - cum_dnom_t
        A.append(-prod + prot); b.append(P["I0"] - cum_dnom[t])
        # robust storage:          prod + prot <= cum_dnom_t + W_t - I0
        A.append(prod + prot); b.append(cum_dnom[t] + P["W"][t] - P["I0"])
        # dual feasibility:  -alpha_t - beta_tk <= -d_dev_k
        for k in range(t + 1):
            row = np.zeros(n)
            row[idx["alpha"][t]] = -1.0
            row[idx["beta"][(t, k)]] = -1.0
            A.append(row); b.append(-P["d_dev"][k])

    # dual feasibility for holding cost:  -pi - rho_k <= -H_k d_dev_k
    for k in range(T):
        row = np.zeros(n)
        row[idx["pi"]] = -1.0
        row[idx["rho"][k]] = -1.0
        A.append(row); b.append(-H[k] * P["d_dev"][k])

    bounds = ([(0, u) for u in P["K_reg"]] +
              [(0, u) for u in P["K_ot"]] +
              [(0, None)] * (n - 2 * T))

    res = linprog(c, A_ub=np.array(A), b_ub=np.array(b),
                  bounds=bounds, method="highs")

    out = {"gamma": gamma, "success": res.success, "message": res.message,
           "n_vars": n, "n_cons": len(A)}
    if not res.success:
        return out

    v = res.x
    x, y = v[idx["x"]], v[idx["y"]]
    protection = np.array([gamma * v[idx["alpha"][t]] +
                           sum(v[idx["beta"][(t, k)]] for k in range(t + 1))
                           for t in range(T)])
    inv_nom = P["I0"] + np.cumsum(x + y) - cum_dnom
    out.update({
        "x": x, "y": y, "production": x + y,
        "inv_nominal": inv_nom,
        "inv_worst_low": inv_nom - protection,    # lowest I_t over U(Gamma)
        "inv_worst_high": inv_nom + protection,   # highest I_t over U(Gamma)
        "worst_case_cost": res.fun + const,       # robust objective value
        "nominal_cost": nominal_cost(P, x, y),
    })
    return out


# --------------------------------------------------------------------------- #
# Helpers / verification
# --------------------------------------------------------------------------- #
def nominal_cost(params, x, y):
    """Total cost of a plan when demand equals d_nom."""
    P = _prepare(params)
    inv = P["I0"] + np.cumsum(x + y) - np.cumsum(P["d_nom"])
    return float(np.sum(P["c_reg"] * x + P["c_ot"] * y + P["h"] * inv))


def _top_gamma_sum(values, gamma):
    """max sum v_k |z_k| s.t. |z_k|<=1, sum|z_k|<=gamma  (greedy, exact)."""
    v = np.sort(values)[::-1]
    full = int(np.floor(min(gamma, len(v))))
    frac = min(gamma, len(v)) - full
    return v[:full].sum() + (frac * v[full] if full < len(v) else 0.0)


def verify_solution(params, sol):
    """Independent check of the dualised terms (no LP duality used):
    returns (worst-case cost by greedy, min over t of worst-case low inventory,
    max over t of worst-case high inventory minus W_t)."""
    P, g = _prepare(params), sol["gamma"]
    H = np.cumsum(P["h"][::-1])[::-1]
    wc_cost = sol["nominal_cost"] + _top_gamma_sum(H * P["d_dev"], g)
    prot = np.array([_top_gamma_sum(P["d_dev"][: t + 1], g)
                     for t in range(P["T"])])
    return (wc_cost,
            float(np.min(sol["inv_nominal"] - prot)),
            float(np.max(sol["inv_nominal"] + prot - P["W"])))


# --------------------------------------------------------------------------- #
# Gamma sweep + export (input for Member 4)
# --------------------------------------------------------------------------- #
def solve_gamma_sweep(params, gammas=range(0, 13)):
    return [solve_robust(params, g) for g in gammas]


def export_results(params, sols, out_dir=RESULTS_DIR):
    params = _prepare(params)
    out_dir.mkdir(parents=True, exist_ok=True)
    base = next(s for s in sols if s["gamma"] == 0 and s["success"])
    plan_rows, sum_rows = [], []
    for s in sols:
        if not s["success"]:
            sum_rows.append({"gamma": s["gamma"], "status": s["message"]})
            continue
        for t in range(params["T"]):
            plan_rows.append({
                "gamma": s["gamma"], "month": int(params["month"][t]),
                "x_regular": round(s["x"][t], 4),
                "y_overtime": round(s["y"][t], 4),
                "total_production": round(s["production"][t], 4),
                "inv_nominal": round(s["inv_nominal"][t], 4),
                "inv_worst_low": round(s["inv_worst_low"][t], 4),
                "inv_worst_high": round(s["inv_worst_high"][t], 4),
            })
        sum_rows.append({
            "gamma": s["gamma"], "status": "optimal",
            "worst_case_cost": round(s["worst_case_cost"], 2),
            "nominal_cost": round(s["nominal_cost"], 2),
            "price_of_robustness_pct": round(
                100 * (s["nominal_cost"] / base["nominal_cost"] - 1), 2),
            "total_regular": round(s["x"].sum(), 2),
            "total_overtime": round(s["y"].sum(), 2),
            "total_production": round(s["production"].sum(), 2),
        })
    _write_csv(out_dir / "robust_plans.csv", plan_rows)
    _write_csv(out_dir / "robust_summary.csv", sum_rows)
    return plan_rows, sum_rows


def _write_csv(path, rows):
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def print_summary(sols):
    """Terminal table of the Gamma sweep."""
    base = next(s for s in sols if s["gamma"] == 0 and s["success"])
    print("-" * 92)
    print(" Budgeted Robust LP (Bertsimas & Sim 2004)  -  Gamma sweep")
    print(f" LP size: {base['n_vars']} variables, {base['n_cons']} constraints")
    print("-" * 92)
    print(f"{'Gamma':>5} | {'Worst-case cost':>15} | {'Nominal cost':>12} | "
          f"{'Price of rob.':>13} | {'Regular':>8} | {'Overtime':>8} | {'Total':>8}")
    print("-" * 92)
    for s in sols:
        if not s["success"]:
            print(f"{s['gamma']:>5} | {s['message']}")
            continue
        por = 100 * (s["nominal_cost"] / base["nominal_cost"] - 1)
        print(f"{s['gamma']:>5} | {s['worst_case_cost']:15,.1f} | "
              f"{s['nominal_cost']:12,.1f} | {por:12.2f}% | "
              f"{s['x'].sum():8.1f} | {s['y'].sum():8.1f} | {s['production'].sum():8.1f}")
    print("-" * 92)


if __name__ == "__main__":
    params = load_parameters()
    sols = solve_gamma_sweep(params)
    export_results(params, sols)
    print_summary(sols)
    print(f" Saved: {(RESULTS_DIR / 'robust_plans.csv').relative_to(ROOT)}, "
          f"{(RESULTS_DIR / 'robust_summary.csv').relative_to(ROOT)}")
