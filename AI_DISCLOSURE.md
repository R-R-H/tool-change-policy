# AI Assistance and Project Contributions

This project was developed with Claude (Anthropic) as an AI coding and engineering assistant. I established the project direction, selected the data, defined requirements, reviewed the methodology and results, and made the final publication decisions.

## What I did

- Established the investigation goals and ground rules: an industry-style study, no fabricated measurements or savings, and no causal claims from correlation.
- Found and supplied the measured laboratory milling data (NASA Ames / UC Berkeley) to extend the investigation beyond synthetic data.
- Defined the requirements for the insert change planner and G-code tool-life checker.
- Spot-checked calculations in the AI4I study, including mechanical power for individual records, failure and rule-mismatch counts, and power thresholds.
- Challenged conclusions that lacked sufficient support, prompting the real-data study, uncertainty analysis, and revised technical brief.
- Reviewed the findings, determined how to frame the results, and decided what to publish.

## What the AI did

- Proposed the research question and validation methods, including leave-one-tool-out testing, held-out policy tuning, 2,000-draw resampling, and independent SQL and Python recomputation.
- Implemented the analysis scripts (`ai4i_study/`, `mill_study/`), SQL cross-checks, web pages in `docs/`, G-code checker, and associated tests (`gcode_checker/`).
- Drafted reports, the technical brief, and project documentation.

## Research Integrity

- Every reported number is computed by repository scripts using public datasets.
- Assumptions and illustrative cost scenarios are explicitly labeled; no realized production savings are claimed.
- Correlation is not presented as causation.
- Errors identified during development are documented in the respective validation reports.
- Anyone reusing the code should rerun the verification scripts and review the documented limitations.
