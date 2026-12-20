# AI Assistance and Project Contributions

This project was developed with Claude (Anthropic) as an AI coding and engineering assistant. I set the direction, chose the data, reviewed the results and decided what to publish.

## What I did

- Set the investigation goals and ground rules: an industry-style study, no fabricated measurements or savings, no causal claims from correlation
- Found and supplied the measured laboratory milling data (NASA Ames / UC Berkeley) to move the study beyond synthetic data
- Defined the requirements for the insert change planner and the G-code tool-life checker
- Spot-checked values myself on the AI4I study: mechanical power for individual records, failure and rule-mismatch counts, and power thresholds
- Challenged conclusions that weren't convincing, which led to the real-data study, the uncertainty analysis and the technical brief
- Decided what to keep, how to frame the findings, and what to publish

## What the AI did

- Proposed the research question and the validation methods (leave-one-tool-out testing, held-out tuning, 2,000-draw resampling, independent SQL and Python re-computation)
- Wrote the analysis scripts (`ai4i_study/`, `mill_study/`), the SQL cross-check, the web pages in `docs/`, the G-code checker and its tests (`gcode_checker/`)
- Drafted the reports, the technical brief and the documentation

## Research integrity

- Every reported number is computed by the scripts in this repository from public data.
- Assumptions and illustrative cost scenarios are labeled; no savings are claimed.
- Correlation is not presented as causation.
- Errors found during the work are listed in each validation report: `ai4i_study/VALIDATION_REPORT.md`, `mill_study/VALIDATION.md` and `gcode_checker/VALIDATION.md`.
- Anyone reusing the code should rerun the verification scripts and read the stated limits.
