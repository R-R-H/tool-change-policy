# Tool Replacement Policy for a CNC Milling Process

**Engineering Investigation Report** · Author: Wasima Raisha Hussain · Data: AI4I 2020 Predictive Maintenance Dataset (synthetic)

---

## Executive Summary

**Problem.** In the milling process modeled by the AI4I 2020 dataset, 141 of 339 machine failures (41.6%) are tool-related: either the tool wore out (tool wear failure, TWF) or it was overloaded (overstrain failure, OSF). Both are governed by one controllable decision: when the cutting tool is replaced.

**Question.** Should tools be replaced at a fixed wear interval, or by a load-adjusted rule that shortens tool life when the spindle torque is high? Which option removes the most tool-related failures for the least tooling cost?

**Key findings (observed in the data):**

- Overstrain failures only occur above a boundary on **tool wear x torque**. The boundary is lowest for L (about 11,000 min·N·m). It is higher for M (at least 11,920) and for H (at least 11,873), but with so few M and H failures the data cannot tell which of those two is higher.
- Tool wear failures only occur at **198 min of wear or more**.
- A **fixed 195-min interval** stops 83% of tool-related failures (76% on held-out data) and uses about 11% more tools than current practice (estimated).
- A **load-adjusted rule** stops all observed tool-related failures, on both the full data and the held-out test set, and uses about 12% more tools. The rule is: replace at 195 min, or sooner when wear x torque reaches 90% of the product type's overstrain boundary.
- A fixed interval that is safe at every observed torque under the documented overstrain rule must be under **143.6 min** (type L), which uses **69.6 tools per 10k min**. The load-adjusted rule uses 51.8. (A 171-min interval happens to avoid every failure in the recorded rows, but 49 high-torque L rows would overstrain at 171 min, so it is not a safe policy. See `VALIDATION_REPORT.md`.)

**Recommendation.** Pilot the load-adjusted replacement rule on one cell. Use spindle-load monitoring to track cumulative wear x torque, and keep a hard cap at 195 min. Before rollout, re-estimate the M and H boundaries with more failure data (they rest on 9 and 2 events).

**Main caveat.** The dataset is synthetic. Its failures follow sharp rules, so the "100% avoided" result shows the method works. It does **not** predict real-shop performance. Real tool wear is stochastic, so expect a smaller reduction and plan to validate with real failure logs.

---

## 1. The System and the Data

The AI4I 2020 dataset (Matzka, 2020) is a **synthetic** dataset that mimics a milling operation. It has 10,000 rows, each one machining process, logged in sequence.

| Variable | Engineering meaning | Unit | Controllable? |
|---|---|---|---|
| Type | Product quality variant, L (60%), M (30%), H (10%) | – | Scheduling |
| Air temperature | Ambient temperature | K | Partly (HVAC) |
| Process temperature | Process temperature | K | Partly (coolant) |
| Rotational speed | Spindle speed | rpm | **Yes**, setpoint |
| Torque | Spindle load | N·m | Indirectly (feed, depth of cut) |
| Tool wear | Cutting time on the current tool | min | **Yes**, via replacement timing |
| TWF, HDF, PWF, OSF, RNF | Failure modes: tool wear, heat dissipation, power, overstrain, random | 0/1 | Outcomes |

**Data quality checks (all rows):** no missing values and no duplicate rows. Product ID prefixes match the Type column. There is some label noise: 9 failures have no failure mode flagged, and 18 rows have a random-failure flag (RNF) but no machine failure. The rows form one sequential machine log in UDI order: tool wear builds up row by row and resets 119 times, so each tool's life can be followed (validation measured a mean completed life of 215.7 min). The policy evaluation below still uses the simpler row-by-row counterfactual; replaying the actual tool sequence is a recommended next step.

![Failure modes](figures/fig1_failure_modes.png)

**Figure 1.** Number of rows flagged with each failure mode (n = 10,000). Tool wear and overstrain (solid) are both controlled by when the tool is replaced, and together they cause 141 of the 339 failures. The bars sum to more than 339 for two reasons: some failure rows carry more than one flag, and 18 random-failure (RNF) flags sit on rows that are not recorded as machine failures.

## 2. Problem Definition

**Why tool-related failures?** Heat dissipation (HDF) and power (PWF) failures depend on process setpoints. Tool wear and overstrain failures depend on **maintenance policy**, which an engineer can change without redesigning the process. An unplanned tool failure risks scrapped parts, damage to the spindle or fixture, and unplanned downtime. But replacing tools too early wastes tool life and adds changeover time. A manager needs the replacement rule that balances these two costs.

**Research question.** *For the CNC milling process in the AI4I 2020 dataset (system), unplanned tool wear and overstrain failures (problem) depend on tool wear, torque and product type (variables). Should the tool replacement rule be a fixed wear interval or a load-adjusted limit (decision)? Compare them by the percentage of tool-related failures avoided and the tools used per 10,000 cutting minutes (measurable outcomes).*

## 3. Method and Engineering Calculations

Numbers come from `analysis.py` (recorded in `outputs/summary.txt`), except the corrections added after validation: the sequential-log facts (119 tool changes, 215.7-min measured mean life, 46.14 tools per 10k min), the 143.6-min torque-safe fixed interval and its 69.6 tools per 10k min, and the 207 / 9 split of the remaining failures. Those come from `validation.py` (recorded in `outputs/validation_summary.txt`).

**3.1 Mechanical power.** P = T·ω, where ω = 2π·n/60. Torque times angular speed is shaft power. Worked example, row 1: n = 1551 rpm gives ω = 162.42 rad/s. With T = 42.8 N·m, P = 6952 W. A code assertion checks this by hand.

**3.2 Strain load.** S = tool wear x torque [min·N·m]. This is a load-time product: how long the cutting edge has worked, multiplied by how hard it is working. It treats a tool cutting at high torque as "aging faster", which is the same idea as cumulative-damage models in fatigue. The data supports S as the right variable: in Figure 2, the overstrain failures lie above a hyperbola (wear = S/torque) rather than above a horizontal wear line.

**3.3 Boundary estimation (from data, not assumed).** For each product type, the true overstrain limit lies between two numbers:

- the **highest S seen without** an overstrain failure, and
- the **lowest S seen with** one.

The gap between them measures uncertainty. For the policy, I used the lower edge (the conservative choice).

| Type | Overstrain events | Highest S, no failure | Lowest S, failure | Gap |
|---|---|---|---|---|
| L | 87 | 10,994 | 11,003 | 9 |
| M | 9 | 11,920 | 12,337 | 417 |
| H | 2 | 11,873 | 13,235 | 1,362 |

The L boundary is tightly defined. The M and H boundaries are uncertain because they rest on few events. Both are clearly above L's, but their brackets overlap, so the data cannot rank M against H (the conservative H value used, 11,873, happens to sit slightly below M's 11,920). Tool wear failures occur between 198 and 253 min of wear, and 5.6% of rows with wear ≥ 200 min have one.

![Overstrain boundary](figures/fig2_overstrain_boundary.png)

**Figure 2.** Tool wear plotted against torque, one panel per product type. Each solid curve is the overstrain boundary for that type, wear = S / torque. Each dashed curve is the load-adjusted replacement limit, at 90% of the boundary. The shaded band is the tool wear failure zone, which starts at 198 min. Every overstrain failure lies above its type's boundary.

**3.4 Current practice estimate.** Wear values are close to uniform between 0 and about 200 min. If every tool is replaced at the same age L, a random snapshot catches it at an average wear of L/2, so L ≈ 2 x mean wear. That gives L = 2 x 107.95 = **215.9 min**, or **46.3 tools per 10,000 cutting minutes**. *This is an estimate.* Validation later measured it from the 119 tool changes in the log: mean life 215.7 min and 46.14 tools per 10,000 cutting minutes.

**3.5 Policy evaluation (counterfactual).**

- A tool-related failure observed at a wear **above** a policy's limit counts as avoided, because under that policy the tool would already have been replaced.
- Tool use is measured as tools per 10k minutes = 10,000 x mean(1/limit).
- **Assumptions:** torque, speed and temperature stay the same under the new policy, and a new tool resets wear to zero.

**3.6 Policies compared.**

- Current practice (estimated).
- Fixed interval at 195 min, just below the first observed tool wear failure (198 min), rounded down to a 5-min step.
- **Load-adjusted rule:** replace when wear reaches min(195, 0.90 x S_lim[type] / torque).
- The fixed interval that matches the load-adjusted rule's failure reduction (found by sweeping).

**3.7 Verification.**

- (a) **Held-out test:** the boundaries and the cap were re-estimated using only a stratified 70% training split. The policies were then scored on the remaining 30%, which the estimation never saw.
- (b) **Sensitivity:** the safety factor was varied from 1.00 to 0.80.
- (c) **Reproducibility:** the script was re-run as a standalone process and finished with exit code 0.

## 4. Results

| Policy | Tool failures avoided (full data) | Held-out test | Tools / 10k min | vs. current |
|---|---|---|---|---|
| Current practice (est.) | 0 of 141 (0%) | 0 of 42 | 46.3 | – |
| Fixed 195 min | 117 of 141 (83.0%) | 32 of 42 (76.2%) | 51.3 | +10.7% |
| **Load-adjusted (SF 0.90, cap 195)** | **141 of 141 (100%)** | **42 of 42 (100%)** | **51.8** | **+11.9%** |
| Fixed 171 min (avoids all recorded failures; not torque-safe) | 141 of 141 (100%) | 42 of 42 (100%) | 58.5 | +26.3% |
| Fixed 143.6 min (safe for all observed torques, documented rule) | 141 of 141 (100%) | not run | 69.6 | +50% |

Data: `outputs/policy_comparison.csv`

- Counting all failure modes, the load-adjusted rule reduces failures from 339 to 216 on the full data (−36.3%) and from 101 to 64 on the held-out set. (An earlier version said 198 and 59: it wrongly counted 18 rows as fixed that have a tool failure **and** a heat or power failure, which the tool policy cannot prevent.)
- Its median planned tool life is 195 min. It shortens tool life in 10.7% of jobs, the high-torque ones, and the 5th percentile of planned life is 181 min.
- **Sensitivity:** for safety factors from 1.00 to 0.80, the rule still avoided every held-out tool failure. Tool use rose steadily from +11.1% to +14.8%.

![Policy trade-off](figures/fig3_policy_tradeoff.png)

**Figure 3.** (a) Percentage of tool-related failures avoided at each fixed replacement interval. Any interval longer than about 170 min lets some overstrain failures through. (b) Failures avoided plotted against tools used. The load-adjusted rule reaches 100% at about the same tool use as the fixed 195-min interval. On the recorded rows a fixed interval needs 171 min to match it; to be safe at every observed torque it needs under 143.6 min.

## 5. Discussion

**Why the load-adjusted rule wins.** A fixed interval treats every job as if it ran at the worst-case torque. Most jobs run at moderate torque and never get near the overstrain boundary, so the fixed interval throws away tool life on them. The load-adjusted rule only shortens life for the high-torque jobs that actually approach the boundary.

**Trade-offs.**

- *Complexity:* the rule needs cumulative torque tracking (spindle-load monitoring through the CNC controller or a power sensor). A fixed interval only needs a timer.
- *Data dependence:* the M and H limits rest on 9 and 2 failures. An error in the boundary moves the limit directly. The 0.90 safety factor and the use of the lower edge of each gap protect against this.
- *Scope:* 216 failures remain: 207 with a heat dissipation or power failure, and 9 with no failure mode flagged. The policy does nothing for these.

**Implementation constraints.** The plant needs torque measured or estimated for each job, operators trained on a variable replacement signal, a tool-crib plan for about 12% more tools, and a way to log every replacement and failure so the boundaries can be updated.

**Economic impact.** There is no cost data, so no dollar savings are claimed. The rule pays off when

  C_failure x (failures avoided per period) > (C_tool + C_change) x (extra tools per period)

At the estimated rates, the extra tool use is about 5.5 tools per 10,000 cutting minutes. The plant must supply C_failure (scrap, downtime, repair), C_tool, C_change, and its real failure rate per period.

**Secondary observations (for follow-up work, not part of this decision).**

- All 115 heat dissipation failures occur where the temperature rise is below 8.6 K **and** spindle speed is below 1380 rpm. All 115 rows in that region failed.
- All 95 power failures occur where shaft power is below 3500 W or above 9000 W. Every row in that region failed.
- Together these suggest a speed and power **operating window** that could be investigated next.

## 6. Assumptions vs. Observations

| Observed in data | Assumed or estimated |
|---|---|
| Failure counts and failure modes | Current replacement age (215.9 min, from the uniform-wear argument) |
| Overstrain boundary gaps by product type | Operating conditions unchanged under the new policy |
| Tool wear failures start at 198 min | A new tool resets wear to 0 |
| Policy scores on full and held-out data | Torque is known or measured for each job |
| HDF and PWF operating regions | Safety factor 0.90 (engineering choice, tested 0.80 to 1.00) |

**Correlation is not causation.** The boundaries describe where failures were observed. In this synthetic dataset they are the generating rules, which is why they are so sharp. In a real shop they would be fuzzier, they might shift with tool supplier, material or coolant, and they would need confirmation from controlled tests or physics-based tool-life models (for example, the Taylor equation, VT^n = C).

## 7. Recommendation

1. **Adopt the load-adjusted replacement rule for a pilot:** replace at min(195 min, 0.90 x S_lim / torque), with S_lim = 10,994 (L), 11,920 (M) and 11,873 (H) min·N·m.
2. Keep the 195-min hard cap as a fallback for jobs where torque is not measured.
3. Log every replacement and failure during the pilot. Then re-estimate the M and H boundaries, which are currently the weakest part of the analysis.
4. Investigate the speed and power operating window as a separate project. It covers 207 of the 216 remaining failures (the other 9 have no failure mode flagged).

## References

- S. Matzka, "Explainable Artificial Intelligence for Predictive Maintenance Applications," *2020 Third International Conference on Artificial Intelligence for Industries (AI4I)*, 2020, pp. 69–74.
- AI4I 2020 Predictive Maintenance Dataset, UCI Machine Learning Repository, https://doi.org/10.24432/C5HS5C (CC BY 4.0).
- F. W. Taylor, "On the Art of Cutting Metals," *Transactions of the ASME*, vol. 28, 1907.
