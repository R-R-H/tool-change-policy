# When Should a Cutting Tool Be Replaced? Condition-Based vs. Scheduled Maintenance

Two engineering studies of the same decision: when to replace a cutting tool.

## Headline study (real data): CNC face mill

[mill_study/REPORT.md](mill_study/REPORT.md) uses the NASA Ames / UC Berkeley mill data set: 16 real tool lives, microscope-measured flank wear, and spindle current, vibration and acoustic emission sensors.

- **Running inserts to the wear limit was the costliest policy** once a failure costs more than about 2.6 tool changes, in 0% of 2,000 resampled tool sets cheapest.
- **Simple sensor levels did not beat cutting time and settings** at estimating wear (0.109 vs 0.078 mm average error, each tool predicted by models that never saw it).
- **Among planned policies, 14 tools can't pick a winner.** On the measured tools a time + settings wear model was cheapest above about 3 tool changes, but across resampled tool sets it won only 44% of the time at a failure cost of 10 tool changes.
- **Never changing late costs 41 to 45% of insert life,** because replicate tools at identical settings differed by up to 56%.

![Resampling](mill_study/figures/fig_mill_resampling.png)

Reproduce: download `mill.mat` from the NASA Ames Prognostics Data Repository (Mill Data Set), then run `python mill_study/mill_study.py path/to/mill.mat`.

Verification: [mill_study/VALIDATION.md](mill_study/VALIDATION.md). `python mill_study/verify_sql.py path/to/mill.mat` recomputes the key numbers independently in SQL (41 of 41 checks pass).

## Planner tool (built on the real-data model)

[docs/planner/index.html](docs/planner/index.html) is a one-page insert change planner: pick material, depth of cut and feed, enter the minutes an insert set has cut, and it shows estimated wear with a safety margin, the planned change point and a recommendation. It uses the time + settings model fitted to all usable NASA tools (`mill_study/export_planner_model.py` writes `docs/planner/model.json`); its margin comes from held-out errors. With GitHub Pages turned on for `/docs`, it is at https://r-r-h.github.io/tool-change-policy/planner/.

## G-code tool-life checker (web tool)

[docs/gcode-checker/index.html](docs/gcode-checker/index.html) reads a CNC milling program, totals feed-move minutes per tool, compares them with tool-life limits (the NASA face-mill model above for face mills in its tested range, user-entered limits for other tools), flags tools that run out mid-job, suggests change points and prints a setup sheet with tool-life counter values. With GitHub Pages on, it is at https://r-r-h.github.io/tool-change-policy/gcode-checker/.

- 46 of 46 hand-calculated checks pass; 20 of 20 tool totals across 11 programs (35,533 public program lines) agree with an independent Python re-computation within 0.01%.
- Details, method and limits: [gcode_checker/README.md](gcode_checker/README.md), [gcode_checker/VALIDATION.md](gcode_checker/VALIDATION.md).

## Method study (synthetic data): AI4I 2020

The first study used the synthetic AI4I 2020 dataset to build and validate the method: a load-adjusted tool-change advisor, a replay dashboard, and an independent check against the dataset's documented rules.

**Decision:** replace tools at a fixed wear interval, or at a limit that adjusts for spindle torque and product type?

**Result:**

- A load-adjusted rule avoided every observed tool-related failure (141 of 141 on the full data, 42 of 42 on a held-out test set). It uses about 12% more tools than estimated current practice.
- A fixed interval that is safe at every observed torque must be under 143.6 min and uses 69.6 tools per 10k min, against 51.8 for the load-adjusted rule.
- An independent check against the documented generation rules is in [VALIDATION_REPORT.md](VALIDATION_REPORT.md).
- See [REPORT.md](REPORT.md) for the full engineering report and executive summary.

![Policy trade-off](figures/fig3_policy_tradeoff.png)

## What this project shows

- Turning a raw dataset into a decision a manager can act on, rather than just a chart
- Physics-based features: shaft power (P = T·ω) and cumulative strain load (wear x torque)
- Failure boundaries estimated from data, with the uncertainty reported for each product type
- Counterfactual evaluation of competing maintenance policies
- Verification with a held-out test set, a safety-factor sensitivity sweep, and a hand-calculation assertion
- A clear separation of observed results from assumptions

## Repository layout

```
advisor.py           tool-change advisor: replays the machine log and writes work orders
docs/                interactive replay dashboard (index.html, engine.js, data.json); serve with GitHub Pages from /docs
validation.py        independent check against the documented generation rules
VALIDATION_REPORT.md verification and validation report
analysis.py          original policy analysis (one script)
REPORT.md            engineering report with executive summary
AI_DISCLOSURE.md     how AI assistance was used
requirements.txt
figures/             fig1 failure modes, fig2 overstrain boundary, fig3 policy trade-off
outputs/             boundaries.csv, policy_comparison.csv, fixed_interval_sweep.csv,
                     safety_factor_sensitivity.csv, summary.txt (every quoted number)
data/                put ai4i2020.csv here (not committed; see below)
docs/gcode-checker/  G-code tool-life checker (index.html, engine.js, demo program)
gcode_checker/       checker tests: hand checks (Node), independent Python cross-check, sample fetcher
```

## Reproduce

```bash
pip install -r requirements.txt
# download ai4i2020.csv from https://doi.org/10.24432/C5HS5C into data/
python analysis.py data/ai4i2020.csv
python validation.py data/ai4i2020.csv
python advisor.py data/ai4i2020.csv    # writes outputs/work_orders_advisor.csv and replay_summary.csv
```

Each script runs in a few seconds and rewrites its files in `figures/` and `outputs/`.

## The advisor (replay results)

| Policy (replayed over the whole log) | Tool failures | Failures of any kind | Tools per 10k cutting min |
|---|---|---|---|
| Recorded log, no advisor | 141 | 339 | 46.1 |
| Advisor, safety factor 0.90, cap 195 min | 0 | 216 | 53.4 |
| Fixed 195 min | 18 | 226 | 51.5 |
| Fixed 170 min | 5 | 216 | 59.2 |
| Fixed 150 min | 0 | 216 | 67.3 |

Data: `outputs/replay_summary.csv`. Every advisor trigger is written to `outputs/work_orders_advisor.csv` for an operator to confirm. At least 216 failures remain under any tool policy: heat dissipation, power, or unlabeled failures that changing the tool can't prevent. The random seed for the train/test split is fixed (42).

## Key numbers

| Policy | Tool failures avoided | Held-out | Tools / 10k min |
|---|---|---|---|
| Current practice (estimated) | 0% | 0% | 46.3 |
| Fixed 195 min | 83.0% | 76.2% | 51.3 |
| Load-adjusted (SF 0.90, cap 195 min) | 100% | 100% | 51.8 |
| Fixed 171 min (recorded rows only; not torque-safe) | 100% | 100% | 58.5 |
| Fixed 143.6 min (safe for all observed torques) | 100% | not run | 69.6 |

## Limitations

- **The dataset is synthetic.** Its failures follow sharp rules, so the perfect avoidance shows the method works, not what a real shop would achieve.
- The rows are one sequential machine log (119 tool changes), but the policy is scored row by row as a counterfactual, not by replaying the tool sequence.
- The current replacement age (215.9 min) was inferred from the wear distribution; validation measured 215.7 min from the tool changes.
- There is no cost data, so the report gives a break-even condition instead of dollar savings.
- The boundaries for product types M and H rest on 9 and 2 failures.

## Data citation

Matzka, S. (2020). AI4I 2020 Predictive Maintenance Dataset. UCI Machine Learning Repository. https://doi.org/10.24432/C5HS5C. Licensed CC BY 4.0.

## Author

Independent study by Wasima Raisha Hussain · [LinkedIn](https://www.linkedin.com/in/wrhussain/)
