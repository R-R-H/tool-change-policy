"""
Independent verification and validation of the tool-replacement analysis
against the documented AI4I 2020 generation rules (UCI, DOI 10.24432/C5HS5C).

The rules below are typed from the UCI documentation exactly as written.
Nothing is tuned to fit the labels.

Usage:  python ai4i_study/validation.py [path/to/ai4i2020.csv]
Writes: outputs/validation_summary.txt, outputs/rule_confusion.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
MODES = ["TWF", "HDF", "PWF", "OSF", "RNF"]
DOC_OSF_LIMIT = {"L": 11000, "M": 12000, "H": 13000}   # min*Nm, documented
DOC_WEAR_ADD = {"L": 2, "M": 3, "H": 5}               # min per process, documented


def confusion(y, p):
    y, p = np.asarray(y, bool), np.asarray(p, bool)
    tp, tn = int((y & p).sum()), int((~y & ~p).sum())
    fp, fn = int((~y & p).sum()), int((y & ~p).sum())
    return {"TP": tp, "TN": tn, "FP": fp, "FN": fn, "match": tp + tn,
            "mismatch": fp + fn, "accuracy": (tp + tn) / len(y)}


def main(path):
    OUT.mkdir(exist_ok=True)
    d = pd.read_csv(path)
    d.columns = ["UDI", "PID", "Type", "Tair", "Tproc", "rpm", "T", "wear",
                 "fail", *MODES]
    d = d.sort_values("UDI").reset_index(drop=True)
    L = []

    # --- Unit conversions and derived quantities ---------------------------
    d["omega"] = d.rpm * 2 * np.pi / 60          # rev/min -> rad/s
    d["P"] = d["T"] * d.omega                     # N*m * rad/s = W
    d["dT"] = d.Tproc - d.Tair                    # K difference (= degC difference)
    d["strain"] = d.wear * d["T"]                 # min * N*m
    r = d.iloc[0]
    assert abs(r.omega - 1551 * 2 * np.pi / 60) < 1e-12
    assert abs(r.P - 42.8 * 162.4203401) < 1e-3
    L += ["UNIT CHECKS (asserted)",
          f"  row 1: {r.rpm} rpm = {r.omega:.4f} rad/s; P = {r['T']} N m x {r.omega:.4f} = {r.P:.1f} W"]

    # --- Documented deterministic rules -------------------------------------
    rules = {
        "HDF": (d.dT < 8.6) & (d.rpm < 1380),
        "PWF": (d.P < 3500) | (d.P > 9000),
        "OSF": d.strain > d.Type.map(DOC_OSF_LIMIT),
    }
    rows = {m: confusion(d[m], p) for m, p in rules.items()}
    # TWF is random (replacement/failure at a random wear in 200-240 min):
    # only a necessary condition can be tested.
    rows["TWF (window 200-240 only)"] = confusion(d.TWF, d.wear.between(200, 240))
    rows["Machine failure = OR(5 mode labels)"] = confusion(d.fail, d[MODES].max(axis=1) == 1)
    conf = pd.DataFrame(rows).T
    conf.to_csv(OUT / "rule_confusion.csv")
    L += ["", "RULE vs LABEL CONFUSION", conf.round(4).to_string()]

    # Floating point sensitivity of the HDF rule
    exact = (d.dT.round(1) < 8.6) & (d.rpm < 1380)
    L += ["", "HDF WITH DECIMAL-EXACT dT (rounded to the data's 0.1 K)",
          f"  {confusion(d.HDF, exact)}"]

    # --- Mismatch investigation --------------------------------------------
    nomode = d[(d.fail == 1) & (d[MODES].max(axis=1) == 0)]
    nomode = nomode.assign(osf_ratio=nomode.strain / nomode.Type.map(DOC_OSF_LIMIT))
    L += ["", f"FAILURES WITH NO MODE FLAG: {len(nomode)}",
          nomode[["UDI", "Type", "dT", "rpm", "T", "P", "wear", "osf_ratio"]].round(2).to_string(index=False)]
    rnf = d[d.RNF == 1]
    L += ["", f"RNF FLAGS: {len(rnf)}; with machine failure = 1: {int(rnf.fail.sum())}; "
              f"of those, also another mode: {int((rnf[['TWF','HDF','PWF','OSF']].max(axis=1) == 1).sum())}"]
    out_win = d[(d.TWF == 1) & ~d.wear.between(200, 240)]
    L += ["", "TWF OUTSIDE DOCUMENTED 200-240 MIN", out_win[["UDI", "Type", "wear", "OSF"]].to_string(index=False)]

    # --- Sequence structure: wear increments and tool lives -----------------
    inc = d.wear.diff()
    ok = (inc > 0) & (inc < 20)
    for lag, name in ((0, "same row"), (1, "previous row")):
        t = d.Type.shift(lag)
        m = ok & t.notna()
        L.append(f"  documented wear add matched by {name}'s Type: "
                 f"{(inc[m] == t[m].map(DOC_WEAR_ADD)).mean():.4f}")
    reset = inc < 0
    life = d.wear.shift(1)[reset]
    twf_end = d.TWF.shift(1)[reset] == 1
    # every process cuts for its wear increment, including the last process of each tool
    # (the same count advisor.py uses), so total cutting minutes = sum of per-process increments
    total_min = d.Type.map(DOC_WEAR_ADD).sum()
    L += ["", "TOOL LIVES FROM THE SEQUENTIAL WEAR RECORD",
          f"  completed tools: {len(life)}; ended in TWF: {int(twf_end.sum())}; planned: {int((~twf_end).sum())}",
          f"  lives outside 200-240 min: {sorted(life[~life.between(200, 240)].astype(int).tolist())}",
          f"  UDI 9016 (no-mode failure at {int(d.loc[d.UDI == 9016, 'wear'].iloc[0])} min) followed by a tool reset: "
          f"{bool(reset[d.index[d.UDI == 9016][0] + 1])}",
          f"  life mean {life.mean():.1f} min (TWF {life[twf_end].mean():.1f}, planned {life[~twf_end].mean():.1f}); "
          f"range {int(life.min())}-{int(life.max())}",
          f"  tools per 10k cutting min (measured): {len(life) + 1} tools / {total_min} min = {10000 * (len(life) + 1) / total_min:.2f}",
          f"  fixed 143.6 min vs measured practice: {100 * (10000 * np.mean(1 / np.full(len(d), 11000 / d['T'].max())) / (10000 * (len(life) + 1) / total_min) - 1):.1f}% more tools",
          f"  earlier estimate (2 x mean wear): {2 * d.wear.mean():.1f} min -> {10000 / (2 * d.wear.mean()):.2f} tools / 10k min"]

    # --- Re-check policy claims ------------------------------------------------
    tool_fail = (d.TWF == 1) | (d.OSF == 1)

    def score(limit):
        limit = np.asarray(limit, float)
        a = int((tool_fail & (d.wear.values > limit)).sum())
        return a, round(100 * a / tool_fail.sum(), 1), round(10000 * np.mean(1 / limit), 2)

    est = {"L": 10993.8, "M": 11919.8, "H": 11872.8}
    L += ["", "POLICY RE-CHECK (failures avoided, %, tools/10k min)",
          f"  load-adjusted, data-estimated limits: {score(np.minimum(195, 0.9 * d.Type.map(est) / d['T']))}",
          f"  load-adjusted, documented limits:     {score(np.minimum(195, 0.9 * d.Type.map(DOC_OSF_LIMIT) / d['T']))}"]
    for t, S in DOC_OSF_LIMIT.items():
        L.append(f"  type {t}: max torque {d.loc[d.Type == t, 'T'].max()} N m -> "
                 f"fixed interval safe for all observed torques: < {S / d.loc[d.Type == t, 'T'].max():.1f} min")
    L.append(f"  type L rows with torque > 11000/171 N m (would overstrain at 171 min): "
             f"{int(((d.Type == 'L') & (d['T'] > 11000 / 171)).sum())}")
    L.append(f"  fixed 143.6 min (L-safe for all torques): {score(np.full(len(d), 11000 / d['T'].max()))}")

    la = np.minimum(195, 0.9 * d.Type.map(est) / d["T"])
    # a row whose tool failure is avoided still fails if it also has a heat or power failure
    rem = d[(d.fail == 1) & ~(tool_fail & (d.wear > la) & (d.HDF == 0) & (d.PWF == 0))]
    cat = np.select([rem.HDF == 1, rem.PWF == 1], ["HDF", "PWF"], "no mode flagged")
    L += ["", f"FAILURES REMAINING AFTER LOAD-ADJUSTED POLICY: {len(rem)} -> "
              f"{pd.Series(cat).value_counts().to_dict()}"]

    L += ["", "PRODUCT MIX", f"  data: {d.Type.value_counts(normalize=True).round(3).to_dict()}  "
                             f"(documented: L 0.5, M 0.3, H 0.2)"]
    (OUT / "validation_summary.txt").write_text("\n".join(L))
    return L


if __name__ == "__main__":
    print("\n".join(main(sys.argv[1] if len(sys.argv) > 1 else HERE / "data" / "ai4i2020.csv")))
