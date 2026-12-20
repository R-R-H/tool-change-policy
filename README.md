# When Should a Cutting Tool Be Replaced?

An independent engineering study of one shop-floor decision: **when to change a cutting tool**. It is built on real CNC milling data from NASA and turned into two free web tools that a machinist or engineer can use.

**Try the tools:** https://r-r-h.github.io/tool-change-policy/

| Part | What it is | Open it |
|---|---|---|
| **1. Face-mill study (real data)** | Compares run-to-limit, scheduled and condition-based tool changes on 16 real tool lives from the NASA Ames / UC Berkeley mill data set | [Report](mill_study/REPORT.md) · [2-page brief (PDF)](mill_study/brief/Tool_Replacement_Study_Brief.pdf) · [Validation](mill_study/VALIDATION.md) |
| **2. Insert change planner** | Enter material, depth of cut, feed and minutes cut; get estimated wear and when to change the inserts | [Live tool](https://r-r-h.github.io/tool-change-policy/planner/) |
| **3. G-code tool-life checker** | Load a CNC program; get cutting minutes per tool, which tools run out mid-job, where to change them, and a printable setup sheet | [Live tool](https://r-r-h.github.io/tool-change-policy/gcode-checker/) · [How it works](gcode_checker/README.md) · [Validation](gcode_checker/VALIDATION.md) |
| **4. Method prototype (synthetic data)** | The first version of the method, built on the AI4I 2020 dataset, with a replay dashboard | [Summary](ai4i_study/README.md) · [Dashboard](https://r-r-h.github.io/tool-change-policy/ai4i-replay/) |

## How the parts connect

```mermaid
flowchart LR
  A["NASA mill data<br/>16 real tool lives"] --> B["Face-mill study<br/>mill_study/"]
  B --> C["Wear model<br/>docs/planner/model.json"]
  C --> D["Insert change planner<br/>one insert set"]
  C --> E["G-code tool-life checker<br/>a whole CNC program"]
  F["AI4I 2020 synthetic data"] --> G["Method prototype<br/>ai4i_study/"]
  G -. "method carried over" .-> B
```

The study fits a wear model from cutting time and settings. Both tools reuse that one model file, so they stay consistent with the study's numbers.

## Main findings (face-mill study)

- **Running inserts to the wear limit was the costliest policy** once a failure costs more than about 2.6 tool changes. It was cheapest in 0% of 2,000 resampled tool sets.
- **Simple sensor levels did not beat cutting time and settings** at estimating wear: 0.109 vs 0.078 mm average error, with each tool predicted by models that never saw it.
- **14 tools can't pick a winner among planned policies.** A time + settings wear model was cheapest on the measured tools above about 3 tool changes, but across resampled tool sets it won only 44% of the time at a failure cost of 10 tool changes.
- **Never changing late costs 41 to 45% of insert life,** because replicate tools at identical settings differed by up to 56%.

![Resampling](mill_study/figures/fig_mill_resampling.png)

**Recommendation:** plan insert changes from cutting time and settings instead of running inserts to the limit. Collect more tool lives before choosing between a schedule and a wear model.

## Repository map

```
mill_study/          Part 1: real-data face-mill study (report, brief, scripts, SQL cross-check, figures)
docs/                Web pages served by GitHub Pages
  index.html           landing page
  planner/             Part 2: insert change planner (model.json is the shared wear model)
  gcode-checker/       Part 3: G-code tool-life checker (index.html, engine.js, demo program)
  ai4i-replay/         Part 4: replay dashboard for the prototype
gcode_checker/       Part 3 tests: 46 hand-calculated checks, independent Python cross-check, sample fetcher
ai4i_study/          Part 4: AI4I 2020 prototype (scripts, report, validation, case study)
AI_DISCLOSURE.md     what the AI did and what I did
requirements.txt     Python packages for the studies
```

## Reproduce

```bash
pip install -r requirements.txt
# Part 1: download mill.mat from the NASA Ames Prognostics Data Repository (Mill Data Set)
python mill_study/mill_study.py path/to/mill.mat
python mill_study/verify_sql.py path/to/mill.mat         # 41 of 41 independent SQL checks
python mill_study/export_planner_model.py path/to/mill.mat  # rewrites docs/planner/model.json
# Part 3 (needs Node.js)
python gcode_checker/fetch_samples.py
node gcode_checker/test_engine.js                         # 46 of 46 hand checks
node gcode_checker/run_engine.js && python gcode_checker/verify_gcode.py   # 20 of 20 tool totals agree
# Part 4: download ai4i2020.csv into ai4i_study/data/, then
python ai4i_study/analysis.py && python ai4i_study/validation.py && python ai4i_study/advisor.py
```

## Limits

- **Small, lab data:** 16 tool lives (14 usable for the decision analysis) on one machine, one face mill and two materials. The resampling shows which findings hold and which don't.
- **No real costs:** costs are ratios (failure cost ÷ tool-change cost), not dollars. The brief's dollar scenarios are illustrative, not savings.
- **The tools are decision support,** built on that same lab model. Check their limits against your own shop's tool lives.
- **The AI4I prototype uses synthetic data,** so its perfect results show the method works, not what a shop would achieve.

## Data and credits

- K. Goebel and A. Agogino, *Mill Data Set*, NASA Ames Prognostics Data Repository; documented in K. Goebel, PhD thesis, UC Berkeley, 1996.
- Matzka, S. (2020). AI4I 2020 Predictive Maintenance Dataset. UCI Machine Learning Repository. https://doi.org/10.24432/C5HS5C. CC BY 4.0.
- Test G-code: CAMotics examples and LinuxCNC `nc_files` (both GPL), downloaded by `gcode_checker/fetch_samples.py`, not stored here.

## Author

Independent study by Wasima Raisha Hussain · [LinkedIn](https://www.linkedin.com/in/wrhussain/). Built with AI assistance; see [AI_DISCLOSURE.md](AI_DISCLOSURE.md).
