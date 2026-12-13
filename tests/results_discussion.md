# CENG327 – Group 15

## Member 4: Results and Discussion

**Project:** Robust Production and Inventory Planning

## 1. Evaluation setup

The nominal production plan and the 13 robust plans (Gamma = 0, 1, ..., 12) were evaluated on the same 1,000 demand scenarios. The scenarios were generated with NumPy's default random generator using **seed = 42**. For each of the 12 months, an independent standardized deviation was sampled from **Uniform[-1, 1]**, and realized demand was calculated as:

$$
D_t^{\text{realized}} = \bar{D}_t + d_t\,\zeta_t
$$

The test scenarios were generated only for evaluation; they were not used to solve either optimization model. Using the same scenarios for every plan makes the comparison fair because every plan experiences identical demand trajectories.

The evaluation follows the **Lost Sales** assumption. In each month, available supply is the previous month's ending inventory plus regular and overtime production. Demand that cannot be met is counted as lost sales and is charged the shortage penalty. It is not carried forward as backlog. Remaining inventory is carried into the next month and incurs the monthly holding cost. Production cost is fixed for a plan, while holding and shortage costs depend on the realized demand scenario.

The reported **maximum observed test cost** is the largest total cost among the 1,000 sampled scenarios for a plan. It is an empirical sample maximum; it is not the theoretical worst-case objective of the robust optimization model.

## 2. Results

All values below are calculated from the 1,000 common test scenarios. Production, shortage, and inventory quantities are measured in lots (one lot represents 100 garments). Costs are in the project's cost units.

| Plan | Mean cost | Max. observed cost | Mean shortage | Scenarios with shortage | Mean inventory | Fill rate |
|---|---:|---:|---:|---:|---:|---:|
| Nominal | 160,933.18 | 194,755.64 | 25.000 | 68.3% | 30.24 | 98.33055% |
| Gamma 0 | 160,933.18 | 194,755.64 | 25.000 | 68.3% | 30.24 | 98.33055% |
| Gamma 1 | 161,960.13 | 189,859.32 | 9.100 | 36.7% | 49.44 | 99.39230% |
| Gamma 2 | 166,222.93 | 185,885.52 | 2.514 | 13.8% | 66.40 | 99.83211% |
| Gamma 3 | 171,436.21 | 182,587.19 | 0.601 | 3.5% | 82.69 | 99.95987% |
| Gamma 4 | 176,607.15 | 183,007.74 | 0.144 | 0.7% | 97.20 | 99.99040% |
| Gamma 5 | 181,550.52 | 187,986.84 | 0.023 | 0.3% | 109.49 | 99.99846% |
| Gamma 6 | 185,719.93 | 192,162.94 | 0.000 | 0.0% | 116.33 | 100.00000% |
| Gamma 7 | 189,523.93 | 195,966.94 | 0.000 | 0.0% | 122.37 | 100.00000% |
| Gamma 8 | 192,954.63 | 199,397.64 | 0.000 | 0.0% | 128.74 | 100.00000% |
| Gamma 9 | 195,894.63 | 202,337.64 | 0.000 | 0.0% | 133.53 | 100.00000% |
| Gamma 10 | 198,644.33 | 205,087.34 | 0.000 | 0.0% | 138.44 | 100.00000% |
| Gamma 11 | 200,997.73 | 207,440.74 | 0.000 | 0.0% | 140.67 | 100.00000% |
| Gamma 12 | 203,116.73 | 209,559.74 | 0.000 | 0.0% | 141.76 | 100.00000% |

No storage-capacity violations were observed for any of the 14 plans in the 1,000 test scenarios.

## 3. Discussion

The nominal plan and the robust plan at Gamma = 0 have identical regular and overtime production vectors in the current instance. Their evaluation metrics are therefore identical. This is consistent with the mathematical role of Gamma = 0: the uncertainty set contains only nominal demand, so the robust formulation reduces to the nominal problem for this dataset.

As Gamma increases, the average test cost rises while shortage decreases. The nominal plan has an average test cost of 160,933.18 and experiences at least one shortage in 68.3% of the scenarios. At Gamma = 3, the shortage-scenario rate falls to 3.5%, and the mean shortage falls from 25.000 to 0.601 lots. The mean test cost is 171,436.21, which is approximately 6.53% above the nominal result.

Gamma = 3 has the lowest maximum observed test cost among the evaluated plans: 182,587.19, compared with 194,755.64 for the nominal plan. Thus, in this sample, Gamma = 3 improves the maximum observed test outcome while requiring a moderate increase in average cost.

Gamma = 6 is the smallest tested uncertainty budget with no shortage observed in the 1,000 scenarios. Its average test cost is 185,719.93, approximately 15.40% above the nominal plan, and its mean ending inventory per month is 116.33 lots compared with 30.24 lots for the nominal plan. Gamma values above 6 did not further reduce the observed shortage metrics in this sample, but they increased average cost and inventory.

These results illustrate the cost-versus-protection trade-off. A lower Gamma can provide a lower average cost but leave more exposure to shortage. A higher Gamma produces more conservative plans, generally increasing production and inventory-related costs while reducing shortage in the test sample. Gamma = 3 is attractive if reducing the maximum observed test cost is the priority; Gamma = 6 is attractive if avoiding observed shortage in this sample is the priority. There is no single best Gamma independent of the decision-maker's risk preference.

## 4. Limitations and interpretation

The 1,000 scenarios sample each month's deviation independently from the full interval **[-1, 1]**. Although every monthly deviation respects its individual bound, a full 12-month trajectory may lie outside the budgeted uncertainty set for a smaller Gamma because the sum of absolute standardized deviations can exceed that Gamma. Therefore, this experiment is a common stress test over the full monthly deviation intervals, not a claim that every scenario belongs to every Gamma-specific uncertainty set.

The absence of observed shortages for Gamma >= 6 is an empirical result for this finite sample. It is not, by itself, a guarantee for every possible demand trajectory. The maximum observed test cost is also sample-dependent and should not be described as a theoretical worst-case cost.

The results depend on the synthetic 12-month dataset, the selected cost and capacity parameters, the Lost Sales assumption, the scenario distribution, and the chosen random seed. Different demand distributions or parameters may lead to a different cost-risk trade-off.

## 5. Conclusion

The evaluation shows that increasing the uncertainty budget reduces shortage exposure in the tested scenarios but increases average cost and inventory. Gamma = 3 achieved the lowest maximum observed test cost, while Gamma = 6 was the smallest tested budget with zero observed shortage scenarios. These results provide a quantitative comparison of the nominal and robust plans and show how the choice of Gamma changes the balance between economy and protection.
