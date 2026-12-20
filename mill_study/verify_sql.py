"""
Independent re-computation of the mill study's key numbers in SQL (SQLite).

mill_study.py computes tool lives, decisions and costs in pandas/numpy. This script
recomputes them from the per-run table with SQL written separately, and compares.
It reuses only the per-run wear measurements and the models' leave-one-tool-out
predictions (outputs/loto_predictions.csv); it does not refit models.

Usage:  python verify_sql.py [path/to/mill.mat]   (run mill_study.py first; the .mat path adds raw-data checks)
Writes: outputs/sql_verification.txt
"""
import sqlite3
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
TWIN = {1: 9, 9: 1, 2: 12, 12: 2, 3: 11, 11: 3, 4: 10, 10: 4, 5: 16, 16: 5,
        6: 15, 15: 6, 7: 13, 13: 7, 8: 14, 14: 8}
TOL = 1e-6
MAT = None
lines, fails = [], []


def check(label, sql_val, py_val, tol=TOL):
    ok = abs(float(sql_val) - float(py_val)) <= tol
    lines.append(f"{'PASS' if ok else 'FAIL'}  {label}: SQL {float(sql_val):.4f} | Python {float(py_val):.4f}")
    if not ok:
        fails.append(label)


def main():
    P = pd.read_csv(OUT / "loto_predictions.csv")
    sweep = pd.read_csv(OUT / "decision_sweep.csv")
    con = sqlite3.connect(":memory:")
    P.to_sql("runs", con, index=False)
    pd.DataFrame(list(TWIN.items()), columns=["case_id", "twin"]).to_sql("twin", con, index=False)

    # 1. wear-model error (mean absolute error)
    for m in ["A_twin", "B_time", "C_sensor", "E_time_sensor"]:
        sql = con.execute(f"SELECT AVG(ABS({m} - VB)) FROM runs WHERE {m} IS NOT NULL").fetchone()[0]
        py = (P[m] - P.VB).abs().mean()
        check(f"MAE {m} (mm)", sql, py)

    # 2. tool life: first run with VB >= 0.30, linearly interpolated from the run before
    con.execute("""
        CREATE TABLE life AS
        WITH o AS (
          SELECT "case" AS case_id, time, VB,
                 LAG(time) OVER (PARTITION BY "case" ORDER BY time) AS t0,
                 LAG(VB)   OVER (PARTITION BY "case" ORDER BY time) AS v0,
                 ROW_NUMBER() OVER (PARTITION BY "case" ORDER BY time) AS rn
          FROM runs),
        f AS (
          SELECT case_id, MIN(time) AS t1 FROM o WHERE VB >= 0.30 GROUP BY case_id)
        SELECT o.case_id,
               CASE WHEN o.rn = 1 THEN o.time
                    ELSE o.t0 + (0.30 - o.v0) * (o.time - o.t0) / (o.VB - o.v0) END AS life
        FROM o JOIN f ON o.case_id = f.case_id AND o.time = f.t1""")
    life_sql = dict(con.execute("SELECT case_id, life FROM life").fetchall())
    lines.append(f"tool lives (min, SQL): { {k: round(v, 1) for k, v in sorted(life_sql.items())} }")
    # same quantity in plain Python, written separately: first run >= 0.30, interpolated from the run before
    for c, g in P.sort_values("time").groupby("case"):
        t, v = list(g.time), list(g.VB)
        i = next((j for j, x in enumerate(v) if x >= 0.30), None)
        if i is None:
            continue
        py_life = t[0] if i == 0 else t[i - 1] + (0.30 - v[i - 1]) * (t[i] - t[i - 1]) / (v[i] - v[i - 1])
        check(f"tool life, case {c} (min)", life_sql[c], py_life)

    # tools in the decision analysis: have a life and a replicate prediction
    tools = [r[0] for r in con.execute("""
        SELECT l.case_id FROM life l
        WHERE EXISTS (SELECT 1 FROM runs r WHERE r."case" = l.case_id AND r.A_twin IS NOT NULL)
        ORDER BY l.case_id""")]
    lines.append(f"tools in decision analysis (SQL): {tools}")
    con.execute("CREATE TABLE tools (case_id INTEGER)")
    con.executemany("INSERT INTO tools VALUES (?)", [(t,) for t in tools])

    # 3. decisions: call = first measured run where the rule fires, else last run
    def decision_sql(flag_expr):
        return f"""
        WITH c AS (
          SELECT t.case_id,
                 COALESCE((SELECT MIN(r.time) FROM runs r
                           JOIN twin w ON w.case_id = r."case"
                           LEFT JOIN life lt ON lt.case_id = w.twin
                           WHERE r."case" = t.case_id AND ({flag_expr})),
                          (SELECT MAX(r.time) FROM runs r WHERE r."case" = t.case_id)) AS call
          FROM tools t)
        SELECT SUM(CASE WHEN c.call > l.life THEN 1 ELSE 0 END),
               SUM(MIN(c.call, l.life))
        FROM c JOIN life l ON l.case_id = c.case_id"""

    cases = [
        ("reactive (run to the wear limit)", None, "r.VB >= 0.30"),
        ("scheduled (share of replicate tool's life)", 0.45, "r.time >= 0.45 * lt.life"),
        ("scheduled (share of replicate tool's life)", 0.75, "r.time >= 0.75 * lt.life"),
        ("model: time + settings", 0.14, "r.B_time >= 0.14"),
        ("model: time + settings", 0.28, "r.B_time >= 0.28"),
        ("condition: sensors only", 0.20, "r.C_sensor >= 0.20"),
        ("condition: time + settings + sensors", 0.22, "r.E_time_sensor >= 0.22"),
    ]
    for fam, setting, flag in cases:
        late, good = con.execute(decision_sql(flag)).fetchone()
        row = sweep[(sweep.policy == fam) & (sweep.setting.isna() if setting is None else (sweep.setting - setting).abs() < 1e-9)].iloc[0]
        tag = f"{fam} @ {setting}"
        check(f"late changes, {tag}", late, row.late)
        check(f"good minutes, {tag}", good, row.good_min, tol=1e-3)
        # cost per 1,000 good min at r = 10, in tool changes
        n = len(tools)
        check(f"cost/1000 min at r=10, {tag}", 1000 * (n + 10 * late) / good,
              1000 * (n + 10 * row.late) / row.good_min, tol=1e-3)

    # 4. data checks from the raw file, read by a different path (record arrays, not objects)
    if MAT:
        import numpy as np
        import scipy.io as sio
        rec = sio.loadmat(MAT, struct_as_record=True)["mill"][0]
        sig = ["smcAC", "smcDC", "vib_table", "vib_spindle", "AE_table", "AE_spindle"]
        bad = []
        for k, x in enumerate(rec):
            mx = max(float(np.nanmax(np.abs(np.asarray(x[s], float)))) for s in sig)
            if mx > 50:
                bad.append((k, int(np.squeeze(x["case"])), int(np.squeeze(x["run"])), round(mx, 1)))
        lines.append(f"runs with any signal above 50 (idx, case, run, max): {bad}")
        check("number of corrupted runs found", len(bad), 2, tol=0)
        dips = [r for r in con.execute("""
            SELECT "case", run, VB, prev FROM (
              SELECT "case", run, VB, LAG(VB) OVER (PARTITION BY "case" ORDER BY time) AS prev FROM runs)
            WHERE prev IS NOT NULL AND VB < prev""")]
        lines.append(f"measured wear going down between runs (case, run, VB, previous VB): {dips}")

    lines.append("")
    lines.append("RESULT: " + ("all checks passed" if not fails else f"{len(fails)} check(s) failed: {fails}"))
    (OUT / "sql_verification.txt").write_text("\n".join(lines))
    return lines


if __name__ == "__main__":
    import sys
    MAT = sys.argv[1] if len(sys.argv) > 1 else None
    print("\n".join(main()))
