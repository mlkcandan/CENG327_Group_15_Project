## Member 3 Exam Question: Protection Level under a Budget of Uncertainty

### Question (single correct answer)

In a budgeted robust production-planning model, monthly demand is

```
d_k = d_nom,k + d_dev,k * z_k,   |z_k| <= 1,   sum_k |z_k| <= Gamma
```

To guarantee non-negative inventory at the end of month 3, the robust model protects against the largest possible total demand increase over months 1–3, called the **protection level** `P_3(Gamma)`. The maximum deviations for months 1, 2 and 3 are **3, 5 and 2 lots**, and **Gamma = 1.5**.

What is `P_3(1.5)`?

- **A.** 10 lots
- **B.** 8 lots
- **C.** 6.5 lots
- **D.** 5 lots
- **E.** 7.5 lots

### Correct answer

**C.** 6.5 lots

### Explanation

The worst case uses the budget on the largest deviations first. Each month can contribute at most its full deviation, because `|z_k| <= 1`.

1. Month 2 uses 1 unit of the budget and adds **5** lots.
2. The remaining 0.5 unit goes to the next largest deviation, month 1, and adds `0.5 × 3 = 1.5` lots.
3. Total: `5 + 1.5 = 6.5` lots.

The robust model therefore requires the nominal inventory at the end of month 3 to be at least 6.5 lots. This is the same value the LP dual gives: with `alpha = 3`, `Gamma·alpha + sum_k max(d_dev,k − alpha, 0) = 4.5 + 2 = 6.5`.

### Why the other options are incorrect

- **A:** `10 = 3 + 5 + 2` lets all three months deviate fully. That corresponds to Gamma = 3 (the box set), not Gamma = 1.5.
- **B:** `8 = 5 + 3` rounds the budget up to Gamma = 2. A fractional budget allows only a fractional deviation in the second month.
- **D:** `5` uses only one unit of the budget and ignores the remaining 0.5.
- **E:** `7.5 = 1.5 × 5` puts the whole budget on month 2. Since `|z_2| <= 1`, a single month cannot contribute more than its own maximum deviation.
