# G-code Tool-Life Checker: Verification and Validation

## 1. Hand-calculated checks (`node gcode_checker/test_engine.js`)

**46 of 46 pass** (`outputs/engine_hand_checks.txt`). Each expected value is worked out by hand in the test file.

| Area | What is checked |
|---|---|
| Linear moves | Metric, inch (G20), incremental (G91); rapids give zero time |
| Arcs | Full circle by I/J, quarter and three-quarter arcs by R and by I/J, clockwise and counterclockwise, helix, XZ plane (G18), absolute centers (G90.1), a space inside a word (`I -20`) |
| Feed modes | G94 (per minute), G95 (per rev), G93 (inverse time) |
| Canned cycles | G81 over three holes, G85 feed in and out, G91 G81 with L4 repeats |
| Parsing | Parenthesis and semicolon comments, block delete, missing G20/G21 warning, macro detection |
| Tools | Same tool called twice accumulates; call counts |
| Face-mill life | NASA model life for cast iron, 0.75 mm, 0.25 mm/rev, 90% margin = 36.30 min; out-of-range flag; wear at life plus margin equals the limit |
| Change plan | Change points between parts and at retracts, counter values, life thrown away, parts per edge, change before start, a single cut longer than tool life |
| Demo program | All three tools' minutes against the hand totals in the test file; feed per rev 0.25 mm |

Public sample, hand check (not in the automated tests): LinuxCNC `gmoccapy_2_tools` T3. Plunge 10 mm at 250 = 0.0400 min; half-turn helix r = 10 mm, 1 mm drop = 31.432 mm at 250 = 0.1257 min; full circle r = 20 mm = 125.664 mm at 2000 = 0.0628 min; half-turn helix r = 10 mm, 2 mm rise = 31.479 mm at 2000 = 0.0157 min. Total 0.2443 min; the engine gives 0.2443 min.

## 2. Second method (`python gcode_checker/verify_gcode.py`)

An independent Python parser, written separately from the JavaScript engine, recomputes feed minutes per tool. It measures arcs a different way: it cuts each arc into chords of at most 0.1 degree and sums them, and it finds R-arc centers by geometry, where the engine uses the closed-form radius x angle.

**20 of 20 tool totals agree within 0.01%** over 11 programs: the demo plus 10 public programs (35,533 lines, 33,366 feed moves) from CAMotics and LinuxCNC (`outputs/cross_check.txt`). The largest difference is 0.00001%.

Both versions share the same conventions (for example, how canned-cycle depth is counted), so this check catches coding and geometry errors, not a wrong convention. The conventions are listed in the README limits.

## 3. Behavior on public programs (`outputs/engine_warnings.txt`)

- Seven CAMotics programs and three LinuxCNC programs parsed with no crashes.
- `camotics_locket_outside.ngc` cuts for 4.48 min before its first tool change; the checker reports that time under "No tool called" with a warning instead of giving it to a tool.
- `linuxcnc_hole-circle.ngc` uses LinuxCNC polar coordinates (`^60`), which the checker does not follow; it warns and still counts the six drill feeds (6 x 0.5 in at 10 in/min = 0.3 min).
- Programs with cutter compensation (G41/G42) get a warning that lengths follow the programmed path.

## 4. Errors caught and corrected during the work

| # | Error | How found | Fix |
|---|---|---|---|
| 1 | My hand calculation for one change-plan test expected a change at minute 14; the engine chose minute 16 | Test failure | The engine was right: minute 16 is exactly the boundary between parts 4 and 5, where the counter reaches the limit, not past it. Corrected the expected values. |
| 2 | Cross-check reported a tool missing on one side (LinuxCNC `comp-g1`, `T0 M6` at the end) | Cross-check | Tools called with zero feed minutes are listed by the engine only; the comparison now treats a missing tool as zero minutes. |
| 3 | Feed moves before any tool call were silently attributed to "none" | Looking at the public results | Added a warning and the "No tool called" label. |
| 4 | Demo button showed default inputs in the tool table while the results used the demo settings | Browser test | Demo settings are now set before the table is built. |
| 5 | Findings said 36.3 min while the setup sheet said 36.2 min for the same face-mill limit | Browser test | The face-mill limit is rounded down to 0.1 min everywhere, and the change plan uses the rounded value that goes on the controller. |
| 6 | A first version of the change-point search could not recommend "change before the run" when the counter was already high | Code review while writing tests | Added a job-start point that is allowed only when the edge has already cut. |

## 5. Open items and limits

- **Cutting speed in the NASA documentation:** the study report gives 826 rev/min; the planner page states 200 m/min. With a 70 mm cutter, 826 rev/min is about 182 m/min. The checker accepts about 165 to 220 m/min so both readings pass; the source of the difference was not resolved.
- Programmed feed time is not measured machine time or time in the cut.
- The face-mill model is valid only for the tested tooling and settings; the checker refuses to use it outside that range.
- The demo program was written for testing, not taken from production. The public programs are hobby and router programs; none is a face-milling job.
