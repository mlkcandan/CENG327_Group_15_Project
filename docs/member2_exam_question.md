# Member 2 exam question: nominal versus budgeted robust planning

**Question (single correct answer).**

A manufacturer plans two periods of production before demand is observed.
Nominal demands are 4 and 6 lots, and maximum deviations are 1 and 2 lots.
Its nominal linear program minimizes regular production, overtime and ending
inventory holding costs, subject to inventory balance, nonnegative inventory
and production/storage capacities. Shortage is forbidden in optimization.
Assume the nominal problem is feasible.

The robust model uses the same costs, initial stock and capacities, minimizes
the worst-case production and holding cost, and enforces inventory feasibility
for every demand in

```text
U(Gamma) = {(4 + z_1, 6 + 2*z_2) :
            |z_1| <= 1, |z_2| <= 1, |z_1| + |z_2| <= Gamma}.
```

Which statement must be true when Gamma = 0?

**A.** The robust plan must cover demands of 5 and 8 lots simultaneously.

**B.** The nominal and robust solvers must return identical production vectors,
even if there are multiple optimal plans.

**C.** The nominal and robust optimal objective values are equal, but their
returned production vectors need not be identical.

**D.** Lost-sales penalty variables must be added to the nominal LP to make it
equivalent to the robust model at Gamma = 0.

**E.** The Gamma = 0 plan is guaranteed to have zero shortage in every held-out
scenario sampled from the full monthly demand intervals.

**Correct answer: C.**

## Explanation

Both absolute deviations are nonnegative. The constraint
`|z_1| + |z_2| <= 0` therefore forces `z_1 = z_2 = 0`, so
`U(0) = {(4, 6)}`. A constraint required for all demands in this singleton is
exactly the corresponding nominal inventory constraint. The worst-case
objective over the singleton also equals the nominal objective. Consequently,
both models have the same feasible production set and objective function, and
their optimal values must agree. An LP can have multiple minimizers, so two
correct solvers or formulations may select different production vectors.

## Why the other options are incorrect

- **A:** The vector `(5, 8)` requires `z_1 = z_2 = 1`, with total absolute
  deviation 2. It is admitted at Gamma = 2, not Gamma = 0.
- **B:** Equality of optimal objective values does not imply uniqueness of the
  optimizer. Identical vectors follow if the optimizer is unique, but that
  assumption is not given.
- **D:** Both optimization models already forbid shortage. Lost-sales penalties
  measure performance when a fixed plan is evaluated under changed demand;
  introducing shortage decisions would change the nominal optimization model.
- **E:** A Gamma = 0 feasibility guarantee covers only nominal demand. Full
  interval scenarios can fall outside `U(0)` and can cause shortages. Observing
  no shortage in a finite sample would not extend that guarantee.

This is an original instructional question written with AI assistance. Its
two-period numbers are hypothetical and are not experimental project results.
