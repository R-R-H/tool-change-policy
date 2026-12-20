# AI Assistance Disclosure

This project was developed with help from Claude (Anthropic), an AI assistant, which acted as a mentor and coding partner.

## What the AI did

- Proposed the engineering question (when to replace a cutting tool) for the AI4I 2020 dataset and, later, for the NASA milling data
- Wrote the Python analysis scripts (`ai4i_study/analysis.py`, `ai4i_study/validation.py`, `ai4i_study/advisor.py`, `mill_study/mill_study.py`), the SQL cross-check (`mill_study/verify_sql.py`), the figures, the web pages in `docs/` (replay dashboard and insert change planner), and drafts of the reports and the technical brief
- Wrote the G-code tool-life checker (`docs/gcode-checker/`), its hand-calculated tests, the independent Python cross-check and the demo test program in `gcode_checker/`
- Suggested the verification methods: leave-one-tool-out testing, held-out policy tuning, 2,000-draw resampling and an independent SQLite re-computation

## What I did

- Set the goal and the ground rules: an industry-style investigation, no fabricated measurements or savings, and no causal claims from correlation
- Asked for every result to be validated against the documented UCI dataset rules, and spot-checked values myself (mechanical power for individual records, failure and mismatch counts, power-threshold counts)
- Found and supplied the NASA Ames milling dataset so the method could be tested on measured tool wear instead of synthetic data
- Pushed back when the outputs were not convincing enough, which led to the second study, the uncertainty analysis and this technical brief
- Specified the G-code tool-life checker: feed moves only, the NASA face-mill model for face milling, user limits for other tools, mid-job flags, change points, a setup sheet with counter values, and testing on public sample G-code
- Decided what to keep, how to frame the findings, and what to publish

## Integrity notes

- Every number in the reports was computed by the scripts in this repository from public data. None were typed in by hand or invented.
- Assumptions and estimates are labeled as such in the reports.
- No dollar savings are claimed: neither dataset contains cost data, so costs are given as ratios.
- Errors found during review are listed in `ai4i_study/VALIDATION_REPORT.md`, `mill_study/VALIDATION.md` and `gcode_checker/VALIDATION.md`.
