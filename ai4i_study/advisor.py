"""
Tool-Change Advisor: replay of the AI4I 2020 machine log
=========================================================

The AI4I 2020 rows are one machine log in time order (UDI). This script
replays that log process by process. Before each process the advisor decides
whether the current tool should be changed, and every decision to change is
written out as a work-order record (the automated action). A human confirms
each work order; the advisor never stops the machine.

Policies
--------
  recorded      the log exactly as it happened (no advisor)
  fixed         change the tool before a part that would carry wear past a fixed interval
  advisor       change the tool before a part when EITHER
                  wear + this part's wear increment > wear cap (195 min), OR
                  wear x planned torque >= SF x overstrain limit for the part type

Process model (documented UCI rules, verified in validation.py)
---------------------------------------------------------------
  * wear on a row is the wear at the START of that process
  * after the process, wear grows by 2 / 3 / 5 min for an L / M / H part
  * overstrain failure (OSF) if wear x torque > 11,000 / 12,000 / 13,000 min N m
  * heat-dissipation and power failures depend on speed, torque and temperature,
    not on the tool, so they are taken from the log unchanged
  * tool wear failure (TWF): in the log, tools end their life (replaced or failed)
    at 198 to 253 min. Any policy whose wear cap is below the shortest observed
    life (198 min) changes every tool before that point, so TWF cannot occur.
    Policies with a longer cap are not simulated (the script refuses them).

Assumption: the torque of each job is known before it runs (from the NC program
or the previous cycle's spindle load). This is the key requirement for the
advisor in a real shop.

Usage:  python ai4i_study/advisor.py [path/to/ai4i2020.csv]
Writes: outputs/work_orders_advisor.csv, outputs/replay_summary.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
OSF_LIMIT = {"L": 11000.0, "M": 12000.0, "H": 13000.0}
WEAR_ADD = {"L": 2, "M": 3, "H": 5}
MIN_OBSERVED_LIFE = 198  # min, shortest completed tool life in the log (validation.py)


def load(path):
    d = pd.read_csv(path)
    d.columns = ["UDI", "PID", "Type", "Tair", "Tproc", "rpm", "T", "wear",
                 "fail", "TWF", "HDF", "PWF", "OSF", "RNF"]
    d = d.sort_values("UDI").reset_index(drop=True)
    # failures the tool policy cannot change: heat, power, and unexplained
    other = (d.HDF == 1) | (d.PWF == 1)
    nomode = (d.fail == 1) & (d[["TWF", "HDF", "PWF", "OSF", "RNF"]].max(axis=1) == 0)
    d["fixed_fail"] = (other | nomode).astype(int)
    return d


def replay(d, policy="advisor", sf=0.90, cap=195, interval=None, log_actions=False):
    """Replay the log under a policy. Returns (summary dict, list of work orders)."""
    if policy == "recorded":
        tool_fail = ((d.TWF == 1) | (d.OSF == 1))
        # every process cuts for its wear increment, whatever the policy
        cutting_min = float(d.Type.map(WEAR_ADD).sum())
        tools = int((d.wear.diff() < 0).sum()) + 1
        return {
            "policy": "recorded (no advisor)", "tools_used": tools,
            "cutting_min": cutting_min, "tools_per_10k_min": 10000 * tools / cutting_min,
            "OSF": int(d.OSF.sum()), "TWF": int(d.TWF.sum()),
            "tool_failures": int(tool_fail.sum()),
            "all_failures": int((tool_fail | (d.fixed_fail == 1)).sum()),
            "alerts_strain": 0, "alerts_cap": 0,
        }, []

    limit_cap = interval if policy == "fixed" else cap
    if limit_cap >= MIN_OBSERVED_LIFE:
        raise ValueError("cap must be below the shortest observed tool life (198 min); "
                         "tool wear failures beyond that are not modelled")

    types = d.Type.values
    torque = d["T"].values
    w, tools, tool_id = 0.0, 1, 1
    osf = all_fail = cut = a_strain = a_cap = 0
    orders = []
    for i in range(len(d)):
        t, T = types[i], torque[i]
        # ---- advisor decision, before the process runs ----
        reason = None
        # never start a part that would carry the tool past the cap
        if w + WEAR_ADD[t] > limit_cap:
            reason = "WEAR_CAP"
        elif policy == "advisor" and w * T >= sf * OSF_LIMIT[t]:
            reason = "STRAIN"
        if reason:
            if log_actions:
                orders.append({"work_order": len(orders) + 1, "before_UDI": int(d.UDI[i]),
                               "tool_id": tool_id, "reason": reason, "tool_wear_min": w,
                               "planned_torque_Nm": T, "part_type": t,
                               "strain_pct_of_limit": round(100 * w * T / OSF_LIMIT[t], 1),
                               "action": "Change tool before next part; operator to confirm"})
            a_strain += reason == "STRAIN"
            a_cap += reason == "WEAR_CAP"
            w, tools, tool_id = 0.0, tools + 1, tool_id + 1
        # ---- run the process ----
        f_osf = w * T > OSF_LIMIT[t]
        osf += f_osf
        all_fail += bool(f_osf or d.fixed_fail.values[i])
        w += WEAR_ADD[t]
        cut += WEAR_ADD[t]
    name = f"fixed {interval} min" if policy == "fixed" else f"advisor (SF {sf:.2f}, cap {cap} min)"
    return {
        "policy": name, "tools_used": tools, "cutting_min": float(cut),
        "tools_per_10k_min": 10000 * tools / cut, "OSF": int(osf), "TWF": 0,
        "tool_failures": int(osf), "all_failures": int(all_fail),
        "alerts_strain": int(a_strain), "alerts_cap": int(a_cap),
    }, orders


def main(path):
    OUT.mkdir(exist_ok=True)
    d = load(path)
    rows = [replay(d, "recorded")[0]]
    adv, orders = replay(d, "advisor", sf=0.90, cap=195, log_actions=True)
    rows.append(adv)
    for sf in (1.00, 0.80):
        rows.append(replay(d, "advisor", sf=sf)[0])
    for iv in (195, 170, 150, 140, 130):
        rows.append(replay(d, "fixed", interval=iv)[0])
    s = pd.DataFrame(rows)
    base = s.tools_per_10k_min.iloc[0]
    s["pct_more_tools_vs_recorded"] = 100 * (s.tools_per_10k_min / base - 1)
    s.round(2).to_csv(OUT / "replay_summary.csv", index=False)
    pd.DataFrame(orders).to_csv(OUT / "work_orders_advisor.csv", index=False)
    return d, s, orders


if __name__ == "__main__":
    _, s, orders = main(sys.argv[1] if len(sys.argv) > 1 else HERE / "data" / "ai4i2020.csv")
    print(s.round(2).to_string(index=False))
    print(f"\nwork orders written: {len(orders)}")
