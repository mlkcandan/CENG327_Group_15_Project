## Member 4 Exam Question: Evaluation of Nominal and Robust Plans

### Question

A nominal production plan and several robust plans are evaluated on the same 1,000 randomly generated demand scenarios. For each plan, the evaluator reports the maximum observed test cost. Which statement correctly describes this metric?

A. It is the theoretical worst-case objective value guaranteed by the robust optimization model for every demand in its uncertainty set.

B. It is the largest total cost observed among the 1,000 sampled test scenarios for that plan.

C. It is the sum of shortage penalties over all 1,000 scenarios.

D. It is the nominal optimization objective, calculated using forecast demand only.

E. It is the largest production cost among the 14 plans, independent of demand.

### Correct answer 

**B.** It is the largest total cost observed among the 1,000 sampled test scenarios for that plan.

### Explanation

For a fixed plan, the evaluator calculates total cost separately for each of the 1,000 test scenarios. The maximum observed test cost is the largest of these 1,000 scenario costs. It is an empirical statistic based on the generated sample. It is different from the robust optimization objective, which is calculated from the model's Gamma-specific uncertainty set.

### Why the other options are incorrect

- **A.** The sample maximum does not establish a guarantee over every demand in the uncertainty set.
- **C.** The metric includes production, holding, and shortage costs for one scenario; it is not the sum of shortage penalties across all scenarios.
- **D.** The nominal objective is calculated from the nominal optimization model, not from the held-out scenario sample.
- **E.** Production cost is plan-dependent but does not by itself define the maximum total test cost, which also includes holding and shortage costs.
