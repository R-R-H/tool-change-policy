// Hand-calculated checks for docs/gcode-checker/engine.js.
// Usage: node gcode_checker/test_engine.js
// Each expected value is worked out by hand in the comment beside it.
const path = require("path"), fs = require("fs");
const g = require(path.join(__dirname, "..", "docs", "gcode-checker", "engine.js"));
const model = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "docs", "planner", "model.json"), "utf8"));
let pass = 0, fail = 0; const log = [];
function near(name, got, exp, tol = 1e-6) {
  const ok = Math.abs(got - exp) <= tol * Math.max(1, Math.abs(exp));
  ok ? pass++ : fail++; log.push(`${ok ? "PASS" : "FAIL"}  ${name}: got ${got}, expected ${exp}`);
}
function is(name, got, exp) { const ok = got === exp; ok ? pass++ : fail++; log.push(`${ok ? "PASS" : "FAIL"}  ${name}: got ${got}, expected ${exp}`); }
const min = (txt, tool = "1") => { const r = g.analyze(txt); const t = r.tools.find(x => x.tool === tool); return t ? t.feedMin : 0; };

// 1. straight line: 100 mm at 100 mm/min = 1 min
near("line G1 X100 F100", min("G21 G90 G94\nT1 M6\nG1 X100 F100"), 1.0);
// 2. inch: 5 in at 10 in/min = 0.5 min
near("inch G20 X5 F10", min("G20 G90\nT1 M6\nG1 X5 F10"), 0.5);
// 3. rapids are not counted
near("rapid G0 X500", min("G21\nT1 M6\nG0 X500 Y500 Z50\nG1 X510 F10"), 1.0);
// 4. full circle, r = 10: 2*pi*10 = 62.8319 mm at F 31.41593 = 2 min
near("full circle G2 I10", min("G21\nT1 M6\nG1 X0 Y0 F31.415926535898\nG2 X0 Y0 I10 J0"), 2.0);
// 5. quarter arc by R: (10,0) to (0,10), r = 10: 15.70796 mm at F 15.70796 = 1 min
near("quarter arc G3 R10", min("G21\nT1 M6\nG0 X10 Y0\nG3 X0 Y10 R10 F15.707963267949"), 1.0);
// 6. negative R = the long way round: 3/4 circle = 3 min at the same feed
near("three-quarter arc G3 R-10", min("G21\nT1 M6\nG0 X10 Y0\nG3 X0 Y10 R-10 F15.707963267949"), 3.0);
// 7. CW quarter from (10,0) to (0,-10) around (0,0) with I-10: 1 min
near("CW quarter G2 I-10", min("G21\nT1 M6\nG0 X10 Y0\nG2 X0 Y-10 I-10 J0 F15.707963267949"), 1.0);
// 8. CW from (10,0) to (0,10) around origin is 3/4 circle: 3 min
near("CW three-quarter G2 I-10", min("G21\nT1 M6\nG0 X10 Y0\nG2 X0 Y10 I-10 J0 F15.707963267949"), 3.0);
// 9. helix: full turn r = 10 and 10 mm drop: sqrt(62.8319^2 + 10^2) = 63.6227 mm at F 63.6227 = 1 min
near("helix G2 Z-10", min("G21\nT1 M6\nG0 X10 Y0 Z0\nG2 X10 Y0 Z-10 I-10 J0 F" + Math.hypot(2 * Math.PI * 10, 10)), 1.0);
// 10. incremental: G91 X50 twice = 100 mm at F 50 = 2 min
near("incremental G91", min("G21 G91\nT1 M6\nG1 X50 F50\nX50"), 2.0);
// 11. feed per rev: 0.2 mm/rev at 500 rev/min = 100 mm/min; 100 mm = 1 min
near("feed per rev G95", min("G21 G95\nT1 M6\nS500 M3\nG1 X100 F0.2"), 1.0);
// 12. inverse time: F2 means the move takes 1/2 min
near("inverse time G93", min("G21 G93\nT1 M6\nG1 X100 F2"), 0.5);
// 13. G81 drill, R2 to Z-10 = 12 mm per hole, 3 holes = 36 mm at 120 = 0.3 min
near("G81 three holes", min("G21 G90\nT1 M6\nG0 Z20\nG99 G81 X0 Y0 R2 Z-10 F120\nX10\nX20\nG80"), 0.3);
// 14. G85 bores feed in and out: 2 * 12 mm = 24 mm at 120 = 0.2 min
near("G85 feed in and out", min("G21 G90\nT1 M6\nG0 Z20\nG85 X0 Y0 R2 Z-10 F120\nG80"), 0.2);
// 15. G91 G81 with L4: R is -18 from initial Z 20 -> 2; Z -12 from R -> -10; 12 mm x 4 = 48 mm at 120 = 0.4 min
near("G91 G81 L4 repeats", min("G21 G90\nT1 M6\nG0 X0 Y0 Z20\nG91 G99 G81 X10 R-18 Z-12 L4 F120\nG80"), 0.4);
// 16. comments, semicolons and block delete are ignored
near("comments ignored", min("G21 (X999)\nT1 M6 ; G1 X999\n/G1 X999 F1\nG1 X10 F10 (X999)"), 1.0);
// 17. same tool called twice accumulates: T1 1 min, T2 2 min, T1 again 1 min
{
  const r = g.analyze("G21\nT1 M6\nG1 X10 F10\nT2 M6\nG1 X30 F10\nT1 M6\nG1 X40 F10");
  near("tool 1 called twice", r.tools.find(t => t.tool === "1").feedMin, 2.0);
  near("tool 2", r.tools.find(t => t.tool === "2").feedMin, 2.0);
  is("tool 1 call count", r.tools.find(t => t.tool === "1").calls.length, 2);
}
// 18. G18 (XZ plane) half circle r = 5 with K offset: pi*5 = 15.708 mm at 15.708 = 1 min
near("G18 half circle", min("G21 G18\nT1 M6\nG0 X0 Z5\nG2 X0 Z-5 K-5 I0 F15.707963267949"), 1.0);
// 19. spaces inside words (I -20) parse
near("space in word", min("G21\nT1 M6\nG0 X20 Y0\nG3 I -20 F125.66370614359"), 1.0);
// 20. absolute arc center G90.1: center (0,0) given absolutely, start (10,0) to (0,10) = 1 min
near("G90.1 absolute IJ", min("G21 G90.1\nT1 M6\nG0 X10 Y0\nG3 X0 Y10 I0 J0 F15.707963267949"), 1.0);
// 21. units warning when G20/G21 missing
is("no-units warning", g.analyze("T1 M6\nG1 X1 F1").warnings.some(w => w.key === "nounits"), true);
// 22. macro detection
is("macro flagged", g.analyze("G21\n#1=5\nG1 X#1 F1").macro, true);

// NASA model life, cast iron, DOC 0.75 mm, feed 0.25 mm/rev, q90 margin, limit 0.30 mm:
// a = -0.1755066 + 0.0756313*0.75 + 0.2746877*0.25 = -0.0501111
// b = 0.0024425 + 0.0053634*0.75 + 0.0018133*0.25 = 0.0069184 mm/min
// T = (0.30 - 0.0989769 + 0.0501111) / 0.0069184 = 36.30 min
{
  const L = g.nasaLife(model, { doc: 0.75, feed: 0.25, steel: 0, margin: "q90", limit: 0.3 });
  near("NASA life cast iron 0.75/0.25 q90", L.life, 36.2997, 1e-4);
  is("NASA in range", L.inRange, true);
  const out = g.nasaLife(model, { doc: 3, feed: 0.25, steel: 0, margin: "q90", limit: 0.3 });
  is("NASA out of range flagged", out.inRange, false);
  // same formula the planner page uses: a + b t + margin = limit
  near("NASA wear at life + margin = limit", L.a + L.b * L.life + L.margin, 0.3);
}

// Change plan: life 10 min, job 4 min per part, counter 3 min, 5 parts, between-parts allowed.
// Crossing at 7 min of job time = part 2 at 3 min. Latest part boundary before 7 = 4 (counter 3+4 = 7).
// After change at 4, next crossing at 14 = part 4 at 2 min; latest boundary 12 (counter 8).
// End of 20 min run: counter 20 - 12 = 8. Wasted: (10-7) + (10-8) = 5 min.
{
  const ev = [{ line: 5, min: 2 }, { line: 9, min: 2 }];
  const safe = [{ line: 2, cum: 0, kind: "tool call" }, { line: 7, cum: 2, kind: "retract" }];
  const p = g.changePlan("1", ev, safe, 4, 10, 3, 5, true);
  is("plan: two changes", p.changes.length, 2);
  near("plan: first change at job minute 4", p.changes[0].cumAt, 4);
  near("plan: counter at first change", p.changes[0].counterAt, 7);
  near("plan: second change at job minute 12", p.changes[1].cumAt, 12);
  near("plan: counter at end", p.counterEnd, 8);
  near("plan: life thrown away", p.wastedMin, 5);
  is("plan: parts per edge", p.partsPerEdge, 2);
  // allowing mid-part retracts: first crossing at 7 -> retract at 4+2 = 6 (counter 9);
  // next crossing at 16, which is exactly the part 4/5 boundary: change there (counter 10, nothing wasted);
  // end counter 20-16 = 4; wasted 1 + 0 = 1. (First hand calc missed that boundary; see VALIDATION.md error log.)
  const q = g.changePlan("1", ev, safe, 4, 10, 3, 5, false);
  near("plan any point: first change at 6", q.changes[0].cumAt, 6);
  near("plan any point: second change at 16", q.changes[1].cumAt, 16);
  near("plan any point: wasted", q.wastedMin, 1);
  near("plan any point: counter at end", q.counterEnd, 4);
  // counter already past life: change before starting
  const b = g.changePlan("1", ev, safe, 4, 10, 12, 1, true);
  is("plan: change before start", b.beforeStart, true);
  // one continuous 12 min cut with a fresh 10 min edge cannot finish
  const c = g.changePlan("1", [{ line: 5, min: 12 }], [{ line: 2, cum: 0, kind: "tool call" }], 12, 10, 0, 1, true);
  is("plan: impossible single cut", c.impossible, true);
}

// Demo program, worked by hand (see gcode_checker/samples/demo_facemill_plate.nc):
// T1: 4 passes x (2.75 mm plunge + 380 mm) = 1531 mm at 206.5 mm/min = 7.414044 min
// T2: 8 holes x (R2 to Z-25 = 27 mm) = 216 mm at 150 = 1.44 min
// T3: contour 2 x (520 + 4 x 15.70796) = 1165.664 mm at 400 = 2.914159; plunges (5 + 3) mm at 150 = 0.053333;
//     circle plunge 5 mm at 150 = 0.033333, circle 125.6637 mm at 400 = 0.314159. Total 3.314985 min
{
  const r = g.analyze(fs.readFileSync(path.join(__dirname, "samples", "demo_facemill_plate.nc"), "utf8"));
  const T = id => r.tools.find(t => t.tool === id);
  near("demo T1 minutes", T("1").feedMin, 1531 / 206.5);
  near("demo T2 minutes", T("2").feedMin, 1.44);
  near("demo T3 minutes", T("3").feedMin, 2 * (520 + 4 * Math.PI * 5) / 400 + 8 / 150 + 5 / 150 + 40 * Math.PI / 400);
  near("demo T1 feed per rev", T("1").feedPerRev, 0.25);
  is("demo no warnings", r.warnings.length, 0);
}

const out = log.join("\n") + `\n\n${pass} of ${pass + fail} hand-calculated checks pass\n`;
fs.mkdirSync(path.join(__dirname, "outputs"), { recursive: true });
fs.writeFileSync(path.join(__dirname, "outputs", "engine_hand_checks.txt"), out);
console.log(out);
process.exit(fail ? 1 : 0);
