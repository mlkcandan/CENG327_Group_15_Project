# Member 1 exam question: demand uncertainty bounds and capacity feasibility

**Question (single correct answer).**

A textile factory plans Month 1 production starting with an initial inventory of 20 lots. The factory can produce at most 100 lots in regular shifts and 40 lots in overtime. Month 1 forecast demand is 130 lots with a maximum deviation of ±25 lots, so actual demand lies in `[105, 155]` lots.

Ending inventory is `initial inventory + total production - demand`, and no stockout is allowed (`ending inventory >= 0`).

What is the minimum total production required in Month 1 to prevent a stockout for every demand in `[105, 155]`, and is this amount feasible within the factory's total capacity?

**A.** 110 lots, feasible

**B.** 135 lots, infeasible

**C.** 135 lots, feasible

**D.** 155 lots, infeasible

**E.** 85 lots, feasible

**Correct answer: C.**

## Explanation

To avoid a stockout over the entire interval `[105, 155]`, available supply (`20 + total production`) must cover at least the maximum possible demand of `130 + 25 = 155` lots. Therefore, minimum required production is `155 - 20 = 135` lots. Total monthly capacity is `100 + 40 = 140` lots, and since `135 <= 140`, this production plan is feasible.

## Why the other options are incorrect

- **A:** Uses only forecast demand (`130 - 20 = 110`) and ignores the `+25` upward deviation.
- **B:** Computes `135` lots correctly, but compares it only with regular capacity (`100`) instead of total capacity (`140`).
- **D:** Forgets to subtract the initial inventory of `20` lots from the upper demand bound `155`.
- **E:** Uses the lower demand bound (`105 - 20 = 85`) instead of the upper bound.
