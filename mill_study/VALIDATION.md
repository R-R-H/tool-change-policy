# Verification and Validation: Mill Study

**Subject:** `mill_study.py` and `REPORT.md` (condition-based vs. scheduled tool replacement)
**Method:** real data has no generating rules to check against, unlike the AI4I study. Verification here means four things:
1. checking the data,
2. checking the models on tools they never saw,
3. recomputing key numbers independently in SQL,
4. measuring how much the conclusions depend on which tools happened to be tested.

Every number in Sections 1 to 4 comes from `verify_sql.py` (`outputs/sql_verification.txt`) or `mill_study.py` (`outputs/summary.txt`, `outputs/bootstrap_cheapest_share.csv`).

---

## 1. Summary

| Check | Result |
|---|---|
| Corrupted signals found by two different loading paths | Same 2 runs both times; removed |
| Wear readings that go down between runs | 2 small dips, both in case 1; left as measurement noise |
| Wear-model errors recomputed in SQL | 4 of 4 match |
| Tool lives recomputed in SQL and in separately written Python | 15 of 15 match |
| Late changes, good minutes, cost at r = 10, for 7 policy settings | 21 of 21 match |
| Corrupted-run count from the second loading path | 1 of 1 matches |
| **Total independent checks** | **41 of 41 pass** |
| Overfitting control | Each tool predicted by models that never saw it; each policy's setting chosen on 13 tools, scored on the 14th |
| Robustness of the main ranking | **Not robust** among planned policies (Section 4) |

## 2. Data checks

- **Corrupted runs.** A signal above 50 (normal readings are 0.1 to 10) flags a run. Reading the file a second way, as record arrays instead of objects, found the same two runs:
  - case 2 run 1, with values near 10³⁴;
  - case 12 run 1, a dead channel with a maximum of 2771.2.

  Both were removed. Case 12 run 1 had no wear measurement. Case 2 run 1 did (VB 0.08 mm), so removing it drops one early point from case 2. Case 2's first run had also been the fresh-insert baseline for its sensor ratios, which is why it mattered.
- **Wear readings that go down.** Flank wear can't physically shrink, so a decrease is measurement noise. Two were found, both in case 1: 0.29 → 0.28 mm at run 9, and 0.50 → 0.44 mm at run 17. They were kept as recorded. The first sits just below the 0.30 mm limit, so it can shift case 1's interpolated tool life slightly. The second is after the limit and doesn't affect any decision.
- **Wear measurement spacing:** every 2 to 13 minutes (median 5). This isn't an error, but it limits how precisely any change can be timed. It applies equally to every policy.

## 3. Independent re-computation in SQL

`verify_sql.py` loads the per-run table into SQLite and recomputes the following with separately written SQL:
- each model's average wear error;
- each tool's life: the first run at or above 0.30 mm, interpolated from the run before (also recomputed in separately written plain Python);
- for 7 policy settings, the late changes, good cutting minutes and cost per 1,000 good minutes at a failure cost of 10 tool changes.

The settings were picked to cover every policy: run to the limit, the replicate schedule at 45% and 75%, the time + settings model at 0.14 and 0.28 mm, sensors only at 0.20 mm, and time + settings + sensors at 0.22 mm.

All agree with the Python results. Good minutes agree within 0.001, because the Python output file is rounded.

**What this does and doesn't check.** It verifies the tool-life, decision and cost logic and the error figures. It does **not** refit the wear models: both pieces of code use the same leave-one-tool-out predictions. The ridge models themselves come from a standard library (scikit-learn), with inputs standardized first.

## 4. Robustness

The 14 tools were resampled with replacement 2,000 times (seed 7). In each resampled set, the held-out setting choice was repeated.

| Conclusion | Holds across resampled sets? |
|---|---|
| Running to the wear limit is costliest once a failure costs more than about 2.6 tool changes | **Yes:** cheapest in 0% of sets at every ratio from 2.6 up |
| Time + settings model is cheapest at a failure cost of 10 tool changes | **No:** cheapest in 44% of sets (replicate schedule 29%, sensors only 24%) |
| Time + settings model costs less than the replicate schedule at r = 10 | **About a coin flip:** cheaper in 54% of sets; cost ratio 0.43 to 1.49 (10th to 90th percentile) |
| A break-even failure cost exists above which the model stays cheapest | **In only 45% of sets** (median 4.6 where it exists) |

The wear models' predictions were reused inside each resampled set, not refit. This probably understates the real uncertainty slightly.

## 5. Errors found and corrected during the study

1. **A corrupted baseline wrecked the first sensor result.** Case 2's corrupted first run had made the sensor model look far worse than it is: 0.234 mm average error in the first, uncorrected analysis, 0.109 mm after the fix.
2. **The schedule was mislabeled.** It was first described as using "the previous tool's life." It actually uses a replicate tool at the same settings, which for half the tools ran later. It's now described as a prior tool-life test at those settings.
3. **The in-sample result was optimistic.** Tuning each policy on the same tools it was scored on made the replicate schedule look cheapest almost everywhere. Choosing settings on 13 tools and scoring the 14th changed the ranking.
4. **The headline was overstated.** "The time + settings model is 38% cheaper" holds on the 14 tools as measured, but not across resampled tool sets. The report now separates firm results from unsettled ones.
5. **Two figure and table labels were corrected:** the tool count on panel b's axis (it said 15 for every policy; one policy covers 14), and the cost chart's title.

## 6. Verdict

| Item | Verdict |
|---|---|
| Data handling | Verified |
| Wear-model comparison (sensors vs. time and settings) | Verified on held-out tools |
| Decision and cost calculations | Verified independently in SQL |
| "Running to the limit is costliest" | **Supported** |
| "Which planned policy is cheapest" | **Not settled by 14 tools**; reported as such |
