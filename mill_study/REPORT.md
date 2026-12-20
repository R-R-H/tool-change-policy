# Condition-Based vs. Scheduled Tool Replacement on a CNC Face Mill

**A Data-Driven Engineering and Economic Assessment** · Wasima Raisha Hussain · Data: NASA Ames / UC Berkeley Mill Data Set (real machining experiments)

---

## Executive Summary

**Decision.** When should a face-mill insert be replaced? The options are: run it to the wear limit (reactive), replace it on a schedule set from a tool-life test at the same settings, or replace it when a model or sensors say it's worn (condition-based).

**What the data supports firmly:**
- **Running inserts to the wear limit is the costliest policy** once a failure costs more than about 2.6 tool changes. It was cheapest in 0% of 2,000 resampled tool sets at those cost ratios.
- **These sensors don't estimate wear better than cutting time and settings.** Each tool was predicted by models that never saw it. Sensors alone averaged 0.109 mm error, against 0.078 mm for time and settings. Adding sensors to time and settings gave 0.079 mm.
- **Being safe is expensive because real tool life is scattered.** Two inserts at identical settings differed by up to 56%. Never changing an insert late cost 41 to 45% of its usable life, under the only two policies that achieved it.

**What the data can't settle:**
- **Which planned policy is cheapest.** On the 14 tools as measured, a wear model from cutting time and settings was cheapest once a failure cost more than about 3 tool changes. At a failure cost of 10 tool changes, it cost 38% less than the replicate-based schedule.
- **That ranking isn't robust.** Across 2,000 resampled tool sets, the time + settings model was cheapest in 44% of sets at that cost ratio, the replicate-based schedule in 29%, and sensors alone in 24%. Its cost relative to the schedule ranged from 0.43 to 1.49 (10th to 90th percentile).
- **Sensors alone were cheapest only in a narrow band,** at failure costs of 1.8 to 2.6 tool changes, and not robustly.

**Recommendation.**
1. Stop running inserts to the wear limit: plan replacement.
2. Plan it from cutting time and cutting settings. A wear model fitted across all settings is the simplest option and needs no new hardware.
3. Don't buy condition monitoring that relies on simple current and acoustic signal levels; they added nothing beyond time and settings.
4. To choose between a schedule and a wear model, collect more tool lives per setting: 14 tools can't separate them.

---

## 1. System and Data

The data comes from milling experiments on a Matsuura MC-510V machining center with a 70 mm face mill and six KC710 coated-carbide inserts.

| Item | Value |
|---|---|
| Cases (tool lives) | 16: 8 settings, each run twice with a new set of inserts (replicates) |
| Settings | Depth of cut 0.75 / 1.5 mm, feed 0.25 / 0.5 mm/rev, cast iron or steel, 826 rev/min |
| Wear measurement | Flank wear VB, under a microscope, between runs (146 of 167 runs) |
| Sensors | Spindle motor current (AC, DC), table and spindle vibration, table and spindle acoustic emission; RMS, 250 Hz |
| Tool-life criterion | VB = 0.30 mm, the usual flank-wear limit in tool-life testing |

**Data quality.**
- Two runs had corrupted signals and were removed: case 2 run 1 (values near 10³⁴) and case 12 run 1 (a dead channel).
- Wear was measured only every 2 to 13 minutes (median 5). That limits how precisely any change can be timed.
- 14 tools enter the decision and cost analysis. Case 6 has one run, so its replicate, case 15, has no tool-life test to schedule from.

## 2. Method

1. **Features.** The steady-cut part of each run is picked out from the spindle current. In that part, mean and standard deviation were computed for each sensor. Each sensor is then expressed as a ratio to its value on the fresh insert.
2. **Wear models, scored leave-one-tool-out.** Every tool is predicted by models that never saw it:
   - **Replicate history:** the other tool at the same settings.
   - **Time + settings:** ridge regression on time, depth of cut, feed, material and their interactions with time.
   - **Sensors only.**
   - **Time + settings + sensors.**
3. **Decisions.** Each policy calls "change the insert" at the first measured run where its rule fires:
   - for the wear models, when predicted VB reaches a trigger (0.12 to 0.30 mm);
   - for the schedule, at a share (0.40 to 1.20) of the replicate tool's life. The replicate is the other insert set run at the same settings. In the experiment, half of the replicates ran after the tool being scored, so it stands for a prior tool-life test at those settings, not for the previous tool in production. It never uses the scored tool's own data.

   A call after the true 0.30 mm crossing counts as **late**.
4. **Cost.** Cost per good cutting minute = (tools used + r × late changes) / good minutes, where r = cost of a failure ÷ cost of one tool change, swept from 1 to 100. **No dollar values are assumed.** Each policy's setting is **chosen on 13 tools and applied to the 14th.**
5. **Uncertainty.** The 14 tools were resampled with replacement 2,000 times. In each resampled set, the held-out setting choice was repeated and the cheapest policy recorded. The wear models' leave-one-tool-out predictions were reused rather than refit.

## 3. Results

### 3.1 Sensors track wear, but not better than time does

Within each tool, spindle DC current and AC current variation rank almost perfectly with wear (median Spearman 1.00). But wear also rises steadily with time, so this alone says nothing.

| Wear model (leave-one-tool-out) | Average error (mm) | Median error (mm) |
|---|---|---|
| Time + settings | **0.078** | 0.054 |
| Time + settings + sensors | 0.079 | 0.056 |
| Replicate history | 0.081 | 0.050 |
| Sensors only | 0.109 | 0.077 |

![Wear and trade-off](figures/fig_mill_wear_and_tradeoff.png)

**Figure 1.** (a) Measured flank wear against cutting time for each tool. Life to the 0.30 mm limit runs from 4.1 min to 59.4 min, depending on settings. (b) Late changes against tool life thrown away, for each policy across its settings. Only the replicate-based schedule (at 45% of replicate life) and the time + settings model (trigger 0.14 mm) reach zero late changes, losing 41% and 45% of life respectively.

### 3.2 Cost on the 14 tools as measured

![Cost sensitivity](figures/fig_mill_cost_sensitivity.png)

**Figure 2.** Cost per 1,000 good cutting minutes, in tool changes. Each policy's setting was chosen on 13 tools and scored on the 14th.

| Failure cost ÷ tool cost | Cheapest policy (held out) | Its cost per 1,000 good min |
|---|---|---|
| 1 to 1.5 | Replicate-based schedule | 59.1 at r = 1 |
| 1.8 to 2.6 | Sensors only | narrow band |
| 3.2 to 100 | Time + settings model (0 late changes) | 76.1 at r = 10 and r = 100 |

At r = 10, the costs per 1,000 good minutes are: time + settings model 76.1, replicate-based schedule 123.6, sensors only 138.1, run to limit 407.8.

### 3.3 How robust is that ranking?

![Resampling](figures/fig_mill_resampling.png)

**Figure 3.** Share of 2,000 resampled tool sets in which each policy is cheapest, at each cost ratio.

| Cost ratio | Run to limit | Replicate schedule | Time + settings | Sensors only | Time + settings + sensors |
|---|---|---|---|---|---|
| 1 | 2% | 35% | 26% | 22% | 16% |
| 3.2 | 0% | 26% | 19% | 45% | 10% |
| 10 | 0% | 29% | 44% | 24% | 3% |
| 100 | 0% | 29% | 45% | 23% | 2.5% |

- **Run to the limit:** cheapest in 0% of resampled sets at every ratio from 2.6 up. This is the robust result.
- **Time + settings vs. the replicate schedule at r = 10:** cost ratio median 0.97, 10th to 90th percentile 0.43 to 1.49. The model was cheaper in 54% of sets, about a coin flip.
- **A break-even ratio** above which the model stays cheapest exists in only 45% of sets. Where it exists, it has median 4.6 (10th to 90th percentile 2.6 to 8.3).

## 4. Discussion

- **Settings explain most of tool life.** Tool life ranged 15-fold across settings, but only up to 56% between replicates. Any policy that uses the settings beats running blind to the limit.
- **These sensors measure load, not wear directly.** Spindle current rises with wear but also with depth of cut, feed and material. Even after normalizing to the fresh insert, the sensors added nothing beyond time and settings.
- **With 14 tools, one late change decides a ranking.** That's why the in-sample, held-out and resampled results disagree about which planned policy is cheapest, while all three agree that running to the limit is worst.
- **Implementation:** the recommended direction needs no new hardware. It needs a log of cutting time per insert and the settings of each job, which most CNC controllers can already record.

## 5. Observed vs. Assumed

| Observed in the data | Assumed or chosen |
|---|---|
| Wear curves, tool lives, replicate scatter | Wear limit VB = 0.30 mm |
| Wear-model errors (leave-one-tool-out) | Failure cost expressed only as a ratio to tool cost |
| Late changes and lost life per policy | A late change costs the same for every tool |
| Corrupted runs | Decisions only at runs where wear was measured |
| Resampled policy rankings | Wear models not refit inside each resample |

**Correlation is not causation.** The sensors correlate with wear because both rise during a cut. That doesn't make them a measure of wear.

## 6. Limitations

- **Small sample:** 14 tool lives on one machine and two materials. The resampling shows the ranking among planned policies isn't settled.
- **Simple sensor features only** (RMS levels). Frequency-domain or pattern features might do better; this study doesn't test them.
- **No real costs:** results are given across cost ratios, not in dollars.
- **Lab conditions:** a production shop has more variety in parts and settings.

## 7. Recommendation

1. **Plan insert replacement; don't run inserts to the wear limit.**
2. **Base the plan on cutting time and settings,** for example a wear model fitted across all settings with a trigger near 0.14 mm when failures are expensive.
3. **Don't fund condition monitoring based on simple current and acoustic levels** for this operation.
4. **Next study:** collect more tool lives per setting to separate the schedule from the wear model, and test richer sensor features against the same baseline.

## References

- K. Goebel and A. Agogino, *Mill Data Set*, NASA Ames Prognostics Data Repository; documented in K. Goebel, PhD thesis, UC Berkeley, 1996.
- ISO 3685:1993, *Tool-life testing with single-point turning tools* (flank-wear tool-life criteria).
- F. W. Taylor, "On the Art of Cutting Metals," *Transactions of the ASME*, vol. 28, 1907.

*Every number comes from `mill_study.py` and is recorded in `outputs/summary.txt` and `outputs/bootstrap_cheapest_share.csv`.*

## Illustrative cost scenarios (assumed dollars)

The data has no prices, so this section rests on assumed inputs. The held-out cost per good cutting minute for each policy was priced with a routine change (6 insert edges at public list prices, plus change downtime at a published shop-rate range) and a late change (an assumed scrapped part plus downtime), then scaled to an assumed number of insert sets worn out per year at 25.2 good cutting minutes per set when run to the limit. Inputs: `cost_scenarios/scenario_inputs.csv`; results: `cost_scenarios/scenario_results.csv`.

![Illustrative yearly cost](cost_scenarios/fig_cost_scenarios.png)

| Yearly saving (assumed) | Low | Middle | High |
|---|---|---|---|
| Model vs. fixed schedule (not settled) | $0.6k | $5.7k | $55.9k |

These are scenarios, not savings: nothing was implemented in any shop. Running inserts to failure is left out of the dollar comparison: the run-to-limit baseline is pessimistic because wear was only checked between runs (13 of 14 inserts were found past the limit). Most shops already change on a schedule, so the realistic comparison is the last row, and resampling shows it is not settled (the model was cheapest in 24 to 45% of resampled sets across these scenarios). Yearly figures scale with the assumed insert sets per year, not with measured production data.
