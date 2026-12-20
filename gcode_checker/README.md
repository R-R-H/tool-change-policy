# G-code Tool-Life Checker

**Decision it supports:** before a CNC milling program runs, which tools will pass their life limit during the run, where should each one be changed, and what tool-life counter values go on the setup sheet?

Web tool: [docs/gcode-checker/index.html](../docs/gcode-checker/index.html). With GitHub Pages on for `/docs`, it is at https://r-r-h.github.io/tool-change-policy/gcode-checker/.

## What it does

1. **Reads the program** and totals feed-move minutes per tool: G1, G2, G3 (exact arc and helix length) and the feed part of canned cycles (G73 to G89). Rapids and dwells are not counted. Units, absolute or incremental moves, arc planes, arc center modes, feed modes (G93, G94, G95), G98/G99 and L/K repeats are handled.
2. **Gets a life limit for each tool:**
   - Face mills inside the tested range: the time + settings wear model from the [NASA mill study](../mill_study/REPORT.md) (`docs/planner/model.json`). Life = minutes until estimated flank wear plus a safety margin reaches the wear limit. Feed per rev comes from the program (F / S); depth of cut and material come from the user. Outside the tested range (depth 0.75 to 1.5 mm, feed 0.25 to 0.5 mm/rev, about 165 to 220 m/min), the model is not used and the user must enter a limit.
   - Other tools: a limit the user enters.
3. **Replays the run** (one or many parts) with each tool's counter and finds where it would pass its limit.
4. **Suggests change points:** the latest safe point before the limit, between parts when possible, otherwise at a tool call or a retract (rapid move up in Z). It reports the life thrown away by changing early, the two mistakes being a late change (tool past its limit) and an early one (life wasted).
5. **Prints a setup sheet:** life limit to set, 90% warning value, counter at start and at the end of the run, parts per edge, and a change-point table with sign-off columns. Also downloads as CSV.

## Demo result (written test program, not a real job)

`samples/demo_facemill_plate.nc`: a 300 x 150 mm cast-iron plate, 70 mm face mill at 826 rev/min and 0.25 mm/rev, depth 0.75 mm, then a drill and an end mill.

| Tool | Feed min per part | Life basis | Life limit | Result over 10 parts (face-mill counter starts at 20 min) |
|---|---|---|---|---|
| T1 face mill | 7.41 | NASA model, standard 90% margin | 36.2 min | Passes its limit in part 3; change between parts 2 and 3 and again between parts 6 and 7 |
| T2 drill | 1.44 | Example limit 60 min | 60 min | OK |
| T3 end mill | 3.31 | Example limit 30 min, counter at 25 | 30 min | Change between parts 1 and 2 |

Changing T1 only between parts throws away 7.9 min of edge life over the run; allowing a change at a mid-part retract cuts that to 2.4 min, at the cost of restarting mid-part (`outputs/demo_plan.txt`). The 60 and 30 min limits are example inputs, not data. The face-mill limit is an estimate from 15 lab tools.

## Reproduce and verify

```bash
python gcode_checker/fetch_samples.py     # public sample programs, pinned commits (not committed)
node gcode_checker/test_engine.js         # 46 hand-calculated checks
node gcode_checker/run_engine.js          # engine totals -> outputs/engine_results.csv
python gcode_checker/verify_gcode.py      # independent Python re-computation and comparison
```

Results: 46 of 46 hand checks pass; 20 of 20 tool totals across 11 programs agree with the independent Python version within 0.01%. Details and the error log: [VALIDATION.md](VALIDATION.md).

## Limits

- **Programmed feed time is not time in the cut.** It includes air cutting and ignores acceleration and feed override. It is a conservative stand-in for tool wear time.
- **Not followed:** macros and variables, subprogram calls (M98, M97), rotation and scaling (G68, G51), cutter-compensation offsets (G41, G42), polar coordinates. The checker warns when it sees them.
- **The face-mill model** comes from one machine, one cutter type (70 mm, KC710 inserts) and two lab materials, with 14 to 15 tool lives. Check limits against your own shop's tool lives.
- **Peck drilling** counts one feed through the depth; re-feeds over the clearance distance are not counted.

## Sample sources

Public test programs, used only as test input and downloaded by `fetch_samples.py`:
- CAMotics examples (Cauldron Development, GPL), commit e84665f
- LinuxCNC `nc_files` (LinuxCNC project, GPL), commit 19dafec
