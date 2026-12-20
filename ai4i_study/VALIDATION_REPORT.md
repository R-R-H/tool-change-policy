# Verification and Validation Report

**Subject:** Tool Replacement Policy analysis (`analysis.py`, `REPORT.md`)
**Reference:** UCI documentation for the AI4I 2020 Predictive Maintenance Dataset, DOI 10.24432/C5HS5C
**Method:** Each documented rule was implemented independently in `validation.py`, taking the thresholds exactly as documented, with nothing tuned to fit the labels. Every number below comes from running that script (`outputs/validation_summary.txt`, `outputs/rule_confusion.csv`).

---

## 1. Summary

- **The three deterministic rules match the labels exactly:** heat dissipation (HDF), power (PWF) and overstrain (OSF) each agree on all 10,000 rows, with no false positives and no false negatives.
- **Tool wear failures (TWF) and random failures (RNF) are random by design**, so they cannot be predicted from the variables. TWF did pass a structural test: every TWF row is the last row of a tool's life.
- **The machine-failure label has 27 inconsistencies:**
  - 9 failures have no failure mode flagged.
  - 18 rows have a random-failure flag but are not recorded as machine failures.
- **The main recommendation still holds within the dataset's own model.** The load-adjusted replacement rule beats any fixed interval by an even wider margin than first reported.
- **Four earlier claims were wrong or unsupported** (Section 6). The most important: the rows are **not** independent snapshots. They form one sequential machine log, which allowed tool life to be measured directly rather than estimated.

## 2. Documented Rules

| Mode | Documented rule | Type |
|---|---|---|
| HDF | ΔT = T_process − T_air < 8.6 K **and** speed < 1380 rpm | Deterministic |
| PWF | P = T·ω < 3500 W **or** > 9000 W | Deterministic |
| OSF | wear × torque > 11,000 (L), 12,000 (M), 13,000 (H) min·N·m | Deterministic |
| TWF | The tool is replaced or fails at a random wear between 200 and 240 min (120 cases: 69 replacements, 51 failures) | Random |
| RNF | Any process has a 0.1% chance of failing, regardless of conditions (5 cases) | Random |
| Machine failure | 1 if at least one mode is true | Logical OR |

## 3. Rule vs. Label Comparison (n = 10,000)

| Mechanism | Matches | Mismatches | False positives | False negatives | Accuracy |
|---|---|---|---|---|---|
| HDF | 10,000 | 0 | 0 | 0 | 100% |
| PWF | 10,000 | 0 | 0 | 0 | 100% |
| OSF | 10,000 | 0 | 0 | 0 | 100% |
| TWF (necessary condition only: 200 ≤ wear ≤ 240) | 9,250 | 750 | 747 | 3 | 92.5% |
| Machine failure = OR of the 5 mode labels | 9,973 | 27 | 18 | 9 | 99.73% |

**TWF note.** The documented TWF rule can't be written as a prediction, because the failure point is random. The window test only checks a necessary condition. The 747 "false positives" are expected: most tools that reach 200 to 240 min are simply replaced rather than failing. A stronger structural test does pass: **all 46 TWF rows are immediately followed by a tool reset** (wear drops back toward zero).

**RNF** can't be tested against the variables at all, because by design it is independent of them.

## 4. Investigation of Every Mismatch

**4.1 HDF is sensitive to floating-point arithmetic.** The rule matches 100% when ΔT is computed with ordinary floating-point subtraction, as in the original analysis. If ΔT is first rounded to 0.1 K, the precision the data is recorded at, the rule misses **12 HDF failures**. These are all rows where ΔT is exactly 8.6 K on paper, but the floating-point result is 8.5999…, which counts as below 8.6. The generator evidently made the same floating-point comparison. The documented rule was **not** changed to force agreement. It is simply reported that "8.6 K exactly" lands on different sides depending on the arithmetic.

**4.2 Nine failures have no mode flagged** (UDI 1438, 2750, 4045, 4685, 5537, 5942, 6479, 8507, 9016).

- None of them meets any deterministic rule.
- The nearest to a boundary is UDI 9016, at 95% of its overstrain limit.
- UDI 9016 is also the only one inside the TWF wear window (210 min), but its tool was not changed afterward, so it is not an unflagged tool wear failure.
- A 0.1% random-failure rate predicts about 10 random failures in 10,000 processes. So these 9 are *consistent with* random failures whose RNF flag is missing. This is a hypothesis, not something the data proves.

**4.3 Eighteen random-failure flags have no machine failure.** Of the 19 RNF flags, 18 are on rows recorded as non-failures. The one RNF row that is a failure also carries another failure mode. So **no failure in the dataset is explained by RNF alone**, which contradicts the documented OR rule. The documentation also lists only 5 RNF cases, not 19.

**4.4 Tool life falls outside the documented 200 to 240 min window.** There are 119 completed tool lives. Six of them fall outside the documented window: 198, 198, 199, 246, 246 and 253 min. Three of those six ended in TWF (UDI 1997 at 198 min, 2865 at 246 min, and 5402 at 253 min; 5402 also carries an overstrain flag).

**4.5 Documented counts differ from the data.**

| Item | Documentation | Data |
|---|---|---|
| Product mix L/M/H | 50/30/20% | 60/30/10% |
| Tool cases | 120 (69 replaced, 51 failed) | 120 tools: 119 completed (73 replaced, 46 failed) plus 1 in use at the end |
| RNF cases | 5 | 19 flags |

**4.6 The wear increment depends on the previous row's product type.** The documentation says H, M and L processes add 5, 3 and 2 min of wear. In the data, the increment matches the **previous** row's type in 100% of cases, compared with 46% for the current row's type. In other words, the wear recorded on a row is the wear at the *start* of that process. The rule holds, with a one-row offset.

## 5. Verification of Calculations and Units

| Calculation | Check | Result |
|---|---|---|
| ω = rpm × 2π/60 | Asserted on row 1: 1551 rpm = 162.4203 rad/s | Pass |
| P = T·ω (N·m × rad/s = W) | Row 1: 42.8 × 162.4203 = 6951.6 W | Pass |
| ΔT in K | A difference in kelvin equals a difference in °C, so no offset is needed | Pass |
| Strain = wear × torque (min·N·m) | Units match the documented OSF thresholds | Pass |
| Overstrain boundaries estimated from data | Each documented threshold lies inside its estimated range: L 10,994 to 11,003 (doc 11,000); M 11,920 to 12,337 (doc 12,000); H 11,873 to 13,235 (doc 13,000) | Pass |
| Current replacement age, estimated as 2 × mean wear = 215.9 min | Measured from the 119 tool resets: mean life 215.7 min | Pass, error 0.1% |
| Tools per 10k min, estimated at 46.32 | Measured: 120 tools over 26,006 cutting min = 46.14 | Pass, error 0.4% |
| Load-adjusted policy using the documented thresholds instead of the estimates | Still 141 of 141 failures avoided; 51.79 tools per 10k min (estimated limits gave 51.82) | Pass. The estimated limits were conservative: H was 8.7% below the documented value, M 0.7% below. |

## 6. Conclusions Not Supported by the Data (Corrections Needed)

1. **"Rows are independent snapshots, not a time series." Wrong.** The data is one sequential log: wear builds up row by row and resets 119 times. The current tool life can therefore be *measured* (215.7 min), and the policy evaluation could be done as a replay of the actual tool sequence instead of a snapshot counterfactual.
2. **"A fixed 171-min interval matches the load-adjusted rule (+26% tools)." Unsupported.** It is true only for the rows that happen to be in the data. Under the documented overstrain rule, 49 L-type rows run at torques high enough to overstrain at 171 min. A fixed interval that is safe at every observed torque must be under 143.6 min for L, which uses **69.64 tools per 10k min: 51% more** than the measured current practice (46.14). The load-adjusted rule uses 51.8, about 12% more. **So the load-adjusted rule's advantage was understated.**
3. **"The speed and power operating window covers the remaining 198 failures." Wrong twice.** The remaining count itself was wrong: 18 rows have a tool failure and also a heat or power failure, so avoiding the tool failure doesn't remove them. 216 failures remain, not 198. The operating window covers 207 of them; the other 9 have no failure mode and can't be addressed by any setpoint. (An earlier version of this report said 189 of 198, repeating the counting error.)
4. **"100% of tool-related failures avoided" is true by construction, not evidence of real-world performance.** The load-adjusted rule is the generator's own overstrain rule scaled by 0.9, and its 195-min cap sits below the generator's random end-of-life window. The held-out test can't detect overfitting, because the labels follow the same deterministic rule in every split. The result shows the policy is *consistent* with the dataset's model, not that it would work in a real shop.
5. **Tool wear failure is not driven by wear level inside the life window.** Tools that failed lasted 216.4 min on average, almost the same as tools that were replaced (215.2 min). In this dataset, TWF is a coin flip at end of life, not a sign of a worn tool. The 195-min cap avoids TWF only because it stops every tool before the random end point.

**Claims that remain supported:** 141 of 339 failures are tool-related; the overstrain boundaries (now confirmed by the documentation); the HDF and PWF operating regions; the unit conversions; the current-practice estimate; and the direction of the policy recommendation.

## 7. Data Leakage Check

- **No machine-learning model was trained**, so there is no feature-to-target leakage in the usual sense.
- **Circular evaluation was present.** The policy limits were estimated from the same labels that were used to score the policy, and those labels come from a deterministic rule. The 70/30 split reduces optimism only for estimating the thresholds. It cannot test whether the result generalizes.
- The split was random across *sequential* rows, so neighboring rows from the same tool life ended up in both sets. This does not change any result here, because the rules are deterministic, but a tool-wise split would be needed if a model were trained.
- **Warnings for any future machine-learning work on this dataset:**
  - Do not use the five mode columns as features for predicting machine failure. Machine failure is defined from them, so that would be target leakage.
  - UDI and row order encode tool wear and tool resets, so they should not be used as features either.

## 8. Validation Verdict

| Item | Verdict |
|---|---|
| Deterministic rules (HDF, PWF, OSF) | Verified: 100% agreement |
| Random mechanisms (TWF, RNF) | Structure verified; counts and windows deviate from the documentation (Section 4) |
| Label consistency | 27 of 10,000 rows (0.27%) are inconsistent; documented as dataset defects |
| Calculations and units | Verified |
| Policy recommendation | **Valid within the dataset's model**; real-world performance not established |
| Report text | Needs corrections 1 to 3 and clearer framing for 4 and 5 (Section 6) |
